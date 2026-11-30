import type { Metadata } from 'next';
import './globals.css';
export const metadata: Metadata = { title: 'ClipForge AI — Viral clips, automatically', description: 'Turn long videos into short-form clips with AI captions.' };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="en"><body>{children}</body></html>; }
