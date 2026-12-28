import type { Metadata, Viewport } from "next";
import "@fontsource-variable/inter";
import "@fontsource-variable/vazirmatn";
import "./globals.css";
import { Providers } from "@/components/providers";

export const metadata: Metadata = {
  title: "CODEPULSE — Competitive Programming Intelligence",
  description: "Understand your progress. Master every problem. Track problems, contests, goals, reviews, and analytics.",
  applicationName: "CODEPULSE",
  manifest: "/manifest.webmanifest",
  appleWebApp: { capable: true, title: "CODEPULSE", statusBarStyle: "black-translucent" },
  icons: {
    icon: [{ url: "/logo.svg", type: "image/svg+xml" }, { url: "/icons/icon-192.png", sizes: "192x192", type: "image/png" }],
    shortcut: "/logo.svg",
    apple: "/apple-touch-icon.png",
  },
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

// Capture the install prompt before React hydrates so the install button never misses it.
const installScript = `
(function(){
  window.addEventListener('beforeinstallprompt', function(event){
    event.preventDefault();
    window.__codepulseInstallPrompt = event;
    window.dispatchEvent(new Event('codepulse:install-ready'));
  });
})();
`;

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" dir="ltr" data-theme="dark" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
        <script dangerouslySetInnerHTML={{ __html: installScript }} />
      </head>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
