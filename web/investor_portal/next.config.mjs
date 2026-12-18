/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  transpilePackages: ["@dph/design-system", "@dph/api-client", "@dph/shared-utils"],
};

export default nextConfig;
