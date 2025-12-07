/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  output: 'standalone',
  env: {
    NEXT_PUBLIC_API_QUERY_URL: process.env.NEXT_PUBLIC_API_QUERY_URL || 'http://localhost:8001',
    NEXT_PUBLIC_RAG_URL: process.env.NEXT_PUBLIC_RAG_URL || 'http://localhost:9000',
  },
  experimental: {
    serverActions: {
      bodySizeLimit: '2mb',
    },
  },
};

module.exports = nextConfig;
