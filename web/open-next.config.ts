import { defineCloudflareConfig } from "@opennextjs/cloudflare";

// The only page is static, so no incremental cache binding is needed.
export default defineCloudflareConfig({});
