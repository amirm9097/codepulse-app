import type { Metadata, Viewport } from "next";
import "@fontsource-variable/inter";
import "@fontsource-variable/vazirmatn";
import "./globals.css";
import { Providers } from "@/components/providers";

export const metadata: Metadata = {
  title: "CODEPULSE — Competitive Programming Intelligence",
  description: "Understand your progress. Master every problem. Track problems, contests, goals, reviews, and analytics.",
  icons: { icon: "/logo.svg", shortcut: "/logo.svg", apple: "/logo.svg" },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#080b09" },
    { media: "(prefers-color-scheme: light)", color: "#f7fbf7" },
  ],
};

const themeScript = `
(function(){
  try {
    var stored = localStorage.getItem('codepulse_theme') || 'system';
    var light = stored === 'light' || (stored === 'system' && window.matchMedia('(prefers-color-scheme: light)').matches);
    document.documentElement.dataset.theme = light ? 'light' : 'dark';
    var lang = localStorage.getItem('codepulse_language');
    if (!lang) lang = (navigator.language || 'en').toLowerCase().indexOf('fa') === 0 ? 'fa' : 'en';
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'fa' ? 'rtl' : 'ltr';
  } catch (e) {}
})();
`;

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" dir="ltr" data-theme="dark" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
