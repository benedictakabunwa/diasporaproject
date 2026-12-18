"""Private Document Vault API: Validated Uploads, Versioning, Malware Hooks, Expiring Links & Access Logs."""

from __future__ import annotations

import re
import uuid

import jwt
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.database import get_db_session
from app.core.deps import (
    AuthenticatedPrincipal,
    get_current_principal,
    require_verification_reviewer,
    require_write_capable_principal,
)
from app.core.exceptions import DPHAppException
from app.integrations.storage_and_malware import (
    ALLOWED_DOCUMENT_MIME_TYPES,
    get_malware_scanner,
    get_private_storage_adapter,
)
from app.models.execution import (
    Document,
    DocumentAccessLog,
    DocumentAccessScope,
    DocumentVersion,
    MalwareScanStatus,
)
from app.models.projects import AssignmentStatus
from app.modules.documents.schemas import (
    AdminVerifyDocumentRequest,
    AppendDocumentVersionRequest,
    DocumentMetadataDto,
    DocumentVersionDto,
    PresignedDownloadLinkDto,
    RegisterDocumentUploadRequest,
)
from app.modules.projects.access import ADMIN_SLUGS, verify_project_read_access
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["Private Document Vault"])


def _sanitize_filename(filename: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", filename.strip())
    return cleaned[:120] or "document.bin"


def _validate_upload_constraints(*, mime_type: str, size_bytes: int) -> None:
    normalized_mime = mime_type.strip().lower()
    if normalized_mime not in ALLOWED_DOCUMENT_MIME_TYPES:
        raise DPHAppException(
            code="UNSUPPORTED_FILE_TYPE",
            message=f"MIME type '{normalized_mime}' is not permitted in the DPH Document Vault.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"allowed_mime_types": sorted(ALLOWED_DOCUMENT_MIME_TYPES)},
        )
    max_bytes = ALLOWED_DOCUMENT_MIME_TYPES[normalized_mime]
    if size_bytes > max_bytes:
        raise DPHAppException(
            code="FILE_SIZE_LIMIT_EXCEEDED",
            message=f"File size ({size_bytes} bytes) exceeds maximum allowed ({max_bytes} bytes) for {normalized_mime}.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


def _serialize_document(doc: Document) -> DocumentMetadataDto:
    return DocumentMetadataDto(
        document_id=str(doc.id),
        project_id=str(doc.project_id) if doc.project_id else None,
        owner_user_id=str(doc.owner_user_id),
        category=doc.category,
        title=doc.title,
        access_scope=doc.access_scope,
        current_version_number=doc.current_version_number,
        verification_status=doc.verification_status,
        retention_policy_tag=doc.retention_policy_tag,
        created_at=doc.created_at.isoformat(),
        versions=[
            DocumentVersionDto(
                version_number=v.version_number,
                original_filename=v.original_filename,
                mime_type=v.mime_type,
                size_bytes=v.size_bytes,
                sha256_checksum=v.sha256_checksum,
                malware_scan_status=v.malware_scan_status,
                malware_scan_provider=v.malware_scan_provider,
                is_sandbox_scan=v.is_sandbox_scan,
                created_at=v.created_at.isoformat(),
            )
            for v in doc.versions
        ],
    )


async def _verify_document_read_permission(
    session: AsyncSession,
    *,
    doc: Document,
    principal: AuthenticatedPrincipal,
) -> None:
    is_admin = bool(principal.roles & ADMIN_SLUGS)
    if is_admin:
        return
    if doc.access_scope == DocumentAccessScope.ADMIN_ONLY.value:
        raise DPHAppException(
            code="DOCUMENT_ACCESS_DENIED",
            message="This document is restricted to platform compliance and administration.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if doc.owner_user_id == principal.user.id:
        return
    if doc.access_scope == DocumentAccessScope.PRIVATE_OWNER.value or doc.project_id is None:
        raise DPHAppException(
            code="DOCUMENT_ACCESS_DENIED",
            message="This private document is accessible only to its owner and Compliance Officers.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    # Scoped to project members (including authorized Family Observers for non-private project evidence)
    await verify_project_read_access(session, project_id=doc.project_id, principal=principal)


@router.post(
    "/documents",
    response_model=DocumentMetadataDto,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and scan a new private document into the DPH Vault (Version 1)",
)
async def register_private_document(
    payload: RegisterDocumentUploadRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> DocumentMetadataDto:
    _validate_upload_constraints(mime_type=payload.mime_type, size_bytes=payload.size_bytes)

    proj_uuid: uuid.UUID | None = None
    if payload.project_id:
        try:
            proj_uuid = uuid.UUID(payload.project_id)
        except ValueError as exc:
            raise DPHAppException(
                code="INVALID_PROJECT_ID",
                message="project_id must be a valid UUID.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc
        project = await verify_project_read_access(
            session, project_id=proj_uuid, principal=principal
        )
        # Ensure uploader is owning Investor, Admin, or an active non-read-only ProjectMember
        is_admin = bool(principal.roles & ADMIN_SLUGS)
        is_member_writer = any(
            m.user_id == principal.user.id
            and not m.is_read_only
            and m.assignment_status in {AssignmentStatus.INVITED.value, AssignmentStatus.ACCEPTED.value}
            for m in project.members
        )
        if project.investor_user_id != principal.user.id and not is_admin and not is_member_writer:
            raise DPHAppException(
                code="PROJECT_UPLOAD_FORBIDDEN",
                message="You do not hold upload authority on this project.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

    doc = Document(
        project_id=proj_uuid,
        owner_user_id=principal.user.id,
        category=payload.category,
        title=payload.title.strip(),
        access_scope=payload.access_scope,
        current_version_number=1,
        verification_status="uploaded_unverified",
        retention_policy_tag=(
            "kyc_retention" if payload.category == "identity_document" else "statutory_7_years"
        ),
    )
    session.add(doc)
    await session.flush()

    safe_name = _sanitize_filename(payload.original_filename)
    scope_prefix = f"projects/{proj_uuid}" if proj_uuid else f"users/{principal.user.id}"
    storage_key = f"private-vault/{scope_prefix}/{doc.id}/v1/{safe_name}"

    scanner = get_malware_scanner()
    scan_result = await scanner.scan_uploaded_object(
        storage_key=storage_key,
        sha256_checksum=payload.sha256_checksum,
        filename=payload.original_filename,
    )

    session.add(
        DocumentVersion(
            document_id=doc.id,
            version_number=1,
            private_storage_key=storage_key,
            original_filename=payload.original_filename.strip(),
            mime_type=payload.mime_type.strip().lower(),
            size_bytes=payload.size_bytes,
            sha256_checksum=payload.sha256_checksum.lower(),
            malware_scan_status=scan_result.status,
            malware_scan_provider=scan_result.provider_name,
            is_sandbox_scan=scan_result.is_sandbox,
            uploaded_by_user_id=principal.user.id,
        )
    )

    await record_audit_event(
        session,
        action="documents.uploaded",
        resource_type="document",
        resource_id=str(doc.id),
        actor_user_id=principal.user.id,
        new_values={
            "category": doc.category,
            "project_id": str(proj_uuid) if proj_uuid else None,
            "malware_scan_status": scan_result.status,
        },
        request=request,
    )
    await session.commit()

    reloaded = await session.scalar(
        select(Document)
        .where(Document.id == doc.id)
        .options(selectinload(Document.versions))
        .execution_options(populate_existing=True)
    )
    assert reloaded is not None
    return _serialize_document(reloaded)


@router.post(
    "/documents/{document_id}/versions",
    response_model=DocumentMetadataDto,
    status_code=status.HTTP_201_CREATED,
    summary="Append a new version to an existing private document",
)
async def append_document_version(
    document_id: uuid.UUID,
    payload: AppendDocumentVersionRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_write_capable_principal),
    session: AsyncSession = Depends(get_db_session),
) -> DocumentMetadataDto:
    _validate_upload_constraints(mime_type=payload.mime_type, size_bytes=payload.size_bytes)

    doc = await session.scalar(
        select(Document)
        .where(Document.id == document_id, Document.deleted_at.is_(None))
        .options(selectinload(Document.versions))
    )
    if doc is None:
        raise DPHAppException(
            code="DOCUMENT_NOT_FOUND",
            message="Document not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if doc.owner_user_id != principal.user.id and not (principal.roles & ADMIN_SLUGS):
        raise DPHAppException(
            code="DOCUMENT_VERSION_FORBIDDEN",
            message="Only the document owner or platform administrators may upload a new version.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    next_ver = doc.current_version_number + 1
    doc.current_version_number = next_ver
    doc.verification_status = "uploaded_unverified"

    safe_name = _sanitize_filename(payload.original_filename)
    scope_prefix = f"projects/{doc.project_id}" if doc.project_id else f"users/{doc.owner_user_id}"
    storage_key = f"private-vault/{scope_prefix}/{doc.id}/v{next_ver}/{safe_name}"

    scanner = get_malware_scanner()
    scan_result = await scanner.scan_uploaded_object(
        storage_key=storage_key,
        sha256_checksum=payload.sha256_checksum,
        filename=payload.original_filename,
    )

    session.add(
        DocumentVersion(
            document_id=doc.id,
            version_number=next_ver,
            private_storage_key=storage_key,
            original_filename=payload.original_filename.strip(),
            mime_type=payload.mime_type.strip().lower(),
            size_bytes=payload.size_bytes,
            sha256_checksum=payload.sha256_checksum.lower(),
            malware_scan_status=scan_result.status,
            malware_scan_provider=scan_result.provider_name,
            is_sandbox_scan=scan_result.is_sandbox,
            uploaded_by_user_id=principal.user.id,
        )
    )

    await record_audit_event(
        session,
        action="documents.version_appended",
        resource_type="document",
        resource_id=str(doc.id),
        actor_user_id=principal.user.id,
        new_values={"version_number": next_ver, "malware_scan_status": scan_result.status},
        request=request,
    )
    await session.commit()

    reloaded = await session.scalar(
        select(Document)
        .where(Document.id == doc.id)
        .options(selectinload(Document.versions))
        .execution_options(populate_existing=True)
    )
    assert reloaded is not None
    return _serialize_document(reloaded)


@router.get(
    "/projects/{project_id}/documents",
    response_model=list[DocumentMetadataDto],
    summary="List private vault documents attached to a project (RBAC-filtered)",
)
async def list_project_documents(
    project_id: uuid.UUID,
    category: str | None = Query(default=None),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[DocumentMetadataDto]:
    await verify_project_read_access(session, project_id=project_id, principal=principal)
    stmt = (
        select(Document)
        .where(Document.project_id == project_id, Document.deleted_at.is_(None))
        .options(selectinload(Document.versions))
        .order_by(Document.created_at.desc())
    )
    if category:
        stmt = stmt.where(Document.category == category)

    docs = (await session.scalars(stmt)).all()
    is_admin = bool(principal.roles & ADMIN_SLUGS)
    visible: list[DocumentMetadataDto] = []
    for d in docs:
        if d.access_scope == DocumentAccessScope.ADMIN_ONLY.value and not is_admin:
            continue
        if (
            d.access_scope == DocumentAccessScope.PRIVATE_OWNER.value
            and d.owner_user_id != principal.user.id
            and not is_admin
        ):
            continue
        visible.append(_serialize_document(d))
    return visible


@router.get(
    "/documents/{document_id}/download-link",
    response_model=PresignedDownloadLinkDto,
    summary="Issue short-lived expiring download URL (verifies RBAC & malware scan and logs access)",
)
async def create_expiring_document_download_link(
    document_id: uuid.UUID,
    request: Request,
    version_number: int | None = Query(default=None, ge=1),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> PresignedDownloadLinkDto:
    doc = await session.scalar(
        select(Document)
        .where(Document.id == document_id, Document.deleted_at.is_(None))
        .options(selectinload(Document.versions))
    )
    if doc is None:
        raise DPHAppException(
            code="DOCUMENT_NOT_FOUND",
            message="Document not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    await _verify_document_read_permission(session, doc=doc, principal=principal)

    target_ver_num = version_number or doc.current_version_number
    ver = next((v for v in doc.versions if v.version_number == target_ver_num), None)
    if ver is None:
        raise DPHAppException(
            code="DOCUMENT_VERSION_NOT_FOUND",
            message=f"Version {target_ver_num} does not exist for this document.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if ver.malware_scan_status != MalwareScanStatus.CLEAN.value:
        raise DPHAppException(
            code="DOCUMENT_QUARANTINED_OR_UNSCANNED",
            message=(
                f"Document version {target_ver_num} cannot be downloaded because its malware "
                f"scan status is '{ver.malware_scan_status}'."
            ),
            status_code=status.HTTP_403_FORBIDDEN,
        )

    settings = get_settings()
    storage = get_private_storage_adapter()
    signed_token, token_jti, expires_at = storage.mint_expiring_download_token(
        storage_key=ver.private_storage_key,
        expires_in_seconds=settings.PRESIGNED_URL_EXPIRY_SECONDS,
    )

    session.add(
        DocumentAccessLog(
            document_id=doc.id,
            version_number=ver.version_number,
            accessed_by_user_id=principal.user.id,
            token_jti=token_jti,
            expires_at=expires_at,
            ip_address=request.client.host if request.client else None,
        )
    )
    await session.commit()

    return PresignedDownloadLinkDto(
        document_id=str(doc.id),
        version_number=ver.version_number,
        expiring_download_url=f"/api/v1/documents/stream/{signed_token}",
        expires_at=expires_at.isoformat(),
        expires_in_seconds=settings.PRESIGNED_URL_EXPIRY_SECONDS,
    )


@router.get(
    "/documents/stream/{signed_token}",
    summary="Validate cryptographically signed expiring private vault download token",
)
async def stream_private_document_by_signed_token(signed_token: str) -> dict[str, object]:
    storage = get_private_storage_adapter()
    try:
        claims = storage.verify_expiring_download_token(signed_token)
    except jwt.PyJWTError as exc:
        raise DPHAppException(
            code="EXPIRED_OR_INVALID_DOWNLOAD_LINK",
            message="The expiring document download link is invalid or has expired.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    return {
        "status": "authorized_private_stream",
        "token_jti": claims["jti"],
        "private_storage_key": claims["key"],
    }


@router.post(
    "/admin/documents/{document_id}/verify",
    response_model=DocumentMetadataDto,
    summary="Verification Officer records document review status",
)
async def verify_document_record(
    document_id: uuid.UUID,
    payload: AdminVerifyDocumentRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_verification_reviewer),
    session: AsyncSession = Depends(get_db_session),
) -> DocumentMetadataDto:
    doc = await session.scalar(
        select(Document)
        .where(Document.id == document_id, Document.deleted_at.is_(None))
        .options(selectinload(Document.versions))
    )
    if doc is None:
        raise DPHAppException(
            code="DOCUMENT_NOT_FOUND",
            message="Document not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    old_status = doc.verification_status
    doc.verification_status = payload.verification_status
    await record_audit_event(
        session,
        action="documents.verification_updated",
        resource_type="document",
        resource_id=str(doc.id),
        actor_user_id=principal.user.id,
        old_values={"verification_status": old_status},
        new_values={
            "verification_status": doc.verification_status,
            "notes": payload.notes.strip(),
        },
        request=request,
    )
    await session.commit()
    return _serialize_document(doc)
