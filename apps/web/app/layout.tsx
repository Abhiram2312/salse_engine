import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Qapitol SDR Research Engine",
  description: "Internal account research and lead qualification console",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
