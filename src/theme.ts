import type { ThemeConfig } from "antd";

export const bilibiliTheme: ThemeConfig = {
  token: {
    colorPrimary: "#FB7299",
    colorInfo: "#00A1D6",
    colorSuccess: "#00B5E5",
    colorWarning: "#FF6699",
    colorBgLayout: "#F4F5F7",
    borderRadius: 8,
    fontFamily:
      '-apple-system, BlinkMacSystemFont, "Helvetica Neue", "PingFang SC", "Microsoft YaHei", sans-serif',
  },
  components: {
    Button: { borderRadius: 18 },
    Card: { borderRadius: 12 },
    Input: { borderRadius: 8 },
  },
};
