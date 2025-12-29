import "./globals.css";

export const metadata = {
  title: "Geophysics OS",
  description: "From field data to defensible geophysical reports—end to end.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#060812] text-white antialiased">
        {children}
      </body>
    </html>
  );
}
