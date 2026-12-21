import type { Metadata, Viewport } from 'next';
import { Instrument_Sans, JetBrains_Mono } from 'next/font/google';
import { headers } from 'next/headers';
import { Toaster } from 'sonner';
import { TooltipProvider } from '@/components/ui/tooltip';
import './globals.css';

const uiFont = Instrument_Sans({ subsets: ['latin'], variable: '--font-ui', display: 'swap' });
const codeFont = JetBrains_Mono({ subsets: ['latin'], variable: '--font-code', display: 'swap' });

export const metadata: Metadata = {
  title: 'NLQuery — ask your database in plain English',
  description:
    'Turn natural-language questions into validated, read-only MySQL. Every query passes safety guardrails and gets a confidence score before you trust it.',
  applicationName: 'NLQuery',
};

export const viewport: Viewport = {
  themeColor: '#0d1321',
  colorScheme: 'dark',
};

export default async function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  // Reading request headers opts every page into per-request rendering,
  // which lets Next.js stamp its scripts with the CSP nonce set in proxy.ts.
  await headers();

  return (
    <html lang="en" className={`dark ${uiFont.variable} ${codeFont.variable}`}>
      <body className="min-h-dvh font-sans text-sm antialiased">
        <TooltipProvider delayDuration={250}>{children}</TooltipProvider>
        <Toaster theme="dark" position="bottom-right" richColors closeButton />
      </body>
    </html>
  );
}
