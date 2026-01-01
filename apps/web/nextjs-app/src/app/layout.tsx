import type { Metadata } from "next";
import "./globals.css";
import { Footer } from "@/components/Footer";

export const metadata: Metadata = {
  title: {
    default: "Geophysics OS",
    template: "Geophysics OS | %s",
  },
  description: "A computational operating system for geophysical investigations. From field data to defensible reports—end to end.",
  openGraph: {
    title: "Geophysics OS",
    description: "A computational operating system for geophysical investigations. From field data to defensible reports—end to end.",
    type: "website",
    images: [
      {
        url: "/brand/logo.png",
        width: 1200,
        height: 630,
        alt: "Geophysics OS",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "Geophysics OS",
    description: "A computational operating system for geophysical investigations.",
    images: ["/brand/logo.png"],
  },
  icons: {
    icon: "/brand/logo.png",
    shortcut: "/brand/logo.png",
    apple: "/brand/logo.png",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#060812] text-white antialiased">
        {children}
        <Footer />
      </body>
    </html>
  );
}
