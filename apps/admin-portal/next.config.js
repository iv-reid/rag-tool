/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  output: 'standalone',
  env: {
    NEXT_PUBLIC_API_COMMAND_URL: process.env.NEXT_PUBLIC_API_COMMAND_URL || 'http://localhost:8000',
    NEXT_PUBLIC_API_QUERY_URL: process.env.NEXT_PUBLIC_API_QUERY_URL || 'http://localhost:8001',
    NEXT_PUBLIC_RAG_URL: process.env.NEXT_PUBLIC_RAG_URL || 'http://localhost:9000',
  },
};

module.exports = nextConfig;
