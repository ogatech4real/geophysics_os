import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      keyframes: {
        float: { "0%,100%": { transform: "translateY(0px)" }, "50%": { transform: "translateY(-10px)" } },
        glow: { "0%,100%": { opacity: "0.55" }, "50%": { opacity: "1" } },
        scan: { "0%": { transform: "translateX(-20%)" }, "100%": { transform: "translateX(120%)" } },
      },
      animation: {
        float: "float 7s ease-in-out infinite",
        glow: "glow 4s ease-in-out infinite",
        scan: "scan 10s linear infinite",
      },
    },
  },
  plugins: [],
};
export default config;
