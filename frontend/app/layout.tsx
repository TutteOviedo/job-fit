import type { Metadata } from "next";
import "./globals.css";
import { ThemeScript } from "@/components/ThemeToggle";

export const metadata: Metadata = {
  title: "JobFit",
  description:
    "Analiza una oferta laboral contra tu perfil y genera un mensaje de LinkedIn y un CV en formato ATS.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="es" suppressHydrationWarning>
      <head>
        <ThemeScript />
      </head>
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
