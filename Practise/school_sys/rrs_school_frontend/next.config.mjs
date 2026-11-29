const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  skipTrailingSlashRedirect: true,
  async rewrites() {
    const backend = process.env.DJANGO_BACKEND_URL || "http://0.0.0.0:8000";
    return [{ source: "/backend/:path*", destination: `${backend}/:path*` }];
  }
};

export default nextConfig;
