import 'package:go_router/go_router.dart';
import '../../features/ai/ai_advisory_screen.dart';
import '../../features/auth/auth_screens.dart';
import '../../features/auth/onboarding_screen.dart';
import '../../features/execution/due_diligence_and_milestones_screens.dart';
import '../../features/profile/kyc_and_security_screen.dart';
import '../../features/projects/projects_and_marketplace_screens.dart';
import '../../features/shell/investor_shell_screen.dart';

final GoRouter dphAppRouter = GoRouter(
  initialLocation: '/',
  routes: <RouteBase>[
    GoRoute(
      path: '/',
      name: 'home',
      builder: (context, state) => const InvestorShellScreen(),
    ),
    GoRoute(
      path: '/onboarding',
      name: 'onboarding',
      builder: (context, state) => const OnboardingScreen(),
    ),
    GoRoute(
      path: '/auth/login',
      name: 'login',
      builder: (context, state) => const LoginScreen(),
    ),
    GoRoute(
      path: '/auth/register',
      name: 'register',
      builder: (context, state) => const RegisterScreen(),
    ),
    GoRoute(
      path: '/kyc',
      name: 'kyc',
      builder: (context, state) => const IdentityAndSecurityScreen(),
    ),
    GoRoute(
      path: '/projects/new',
      name: 'new_project_request',
      builder: (context, state) => const ProjectRequestCreateScreen(),
    ),
    GoRoute(
      path: '/marketplace',
      name: 'marketplace',
      builder: (context, state) => const VerifiedMarketplaceScreen(),
    ),
    GoRoute(
      path: '/due-diligence',
      name: 'due_diligence',
      builder: (context, state) => const PropertyDueDiligenceScreen(),
    ),
    GoRoute(
      path: '/milestones',
      name: 'milestones',
      builder: (context, state) => const MilestonesAndInspectionsScreen(),
    ),
    GoRoute(
      path: '/ai-advisory',
      name: 'ai_advisory',
      builder: (context, state) => const AiAdvisoryScreen(),
    ),
  ],
);
