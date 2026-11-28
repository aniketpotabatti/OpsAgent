/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  serverExternalPackages: ['@copilotkit/runtime', '@ag-ui/client'],
};

module.exports = nextConfig;
