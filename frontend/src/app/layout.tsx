import type { Metadata } from "next";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import localFont from "next/font/local";
import "@/styles/index.css";
import ClientLayout from "@/components/ClientLayout";
import { translate, UI_LANGUAGE } from "@/lib/i18n";
import { AppSettingsProvider } from "@/lib/settings/AppSettingsContext";
import { InlineScript } from "@/components/InlineScript";
import { UploadManagerProvider } from "@/lib/uploads/UploadManager";
import { channelFaviconUrl, channelManifestUrl, DEFAULT_RELEASE_CHANNEL } from "@/lib/settings/releaseChannel";
import { DEFAULT_MODE, DEFAULT_THEME, LEGACY_THEMES, paletteOf, THEME_IDS } from "@/lib/settings/themePalettes";

const THEME_INIT_SCRIPT = `(function(){try{var d=document.documentElement,ids=${JSON.stringify(THEME_IDS)},legacy=${JSON.stringify(LEGACY_THEMES)},t=localStorage.getItem('olc-theme'),m=localStorage.getItem('olc-theme-mode'),l=t&&legacy[t];if(l&&(ids.indexOf(t)<0||(m!=='light'&&m!=='dark'&&m!=='auto'))){t=l.theme;m=(m==='light'||m==='dark')?m:l.mode;}if(ids.indexOf(t)<0)t=${JSON.stringify(DEFAULT_THEME)};if(m!=='light'&&m!=='dark'&&m!=='auto')m=${JSON.stringify(DEFAULT_MODE)};if(m==='auto')m=window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';d.setAttribute('data-theme',t);d.setAttribute('data-mode',m);}catch(e){}})();`;

const materialSymbols = localFont({
  src: "../../node_modules/material-symbols/material-symbols-outlined.woff2",
  variable: "--font-material-symbols",
  weight: "100 700",
  display: "block",
  preload: false,
});

export const metadata: Metadata = {
  title: "Bobine - Administration",
  description: translate("app.metaDescription"),
  manifest: channelManifestUrl(DEFAULT_RELEASE_CHANNEL),
};

export const viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover" as const,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: paletteOf(DEFAULT_THEME, "light").bg },
    { media: "(prefers-color-scheme: dark)", color: paletteOf(DEFAULT_THEME, "dark").bg },
  ],
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang={UI_LANGUAGE}
      data-theme={DEFAULT_THEME}
      data-mode="light"
      className={`${GeistSans.variable} ${GeistMono.variable} ${materialSymbols.variable}`}
      suppressHydrationWarning
    >
      <head>
        <meta name="mobile-web-app-capable" content="yes" />
        <meta name="apple-mobile-web-app-capable" content="yes" />
        <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />
        <link rel="icon" type="image/png" href={channelFaviconUrl(DEFAULT_RELEASE_CHANNEL)} />
        <link rel="apple-touch-icon" href="/icon-192.png" />
        <InlineScript html={THEME_INIT_SCRIPT} />
      </head>
      <body>
        <AppSettingsProvider>
          <UploadManagerProvider>
            <ClientLayout>{children}</ClientLayout>
          </UploadManagerProvider>
        </AppSettingsProvider>
      </body>
    </html>
  );
}

