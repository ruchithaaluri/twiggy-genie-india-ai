import type { Metadata } from "next";
import "./globals.css";
import { AppProvider } from "@/context/AppContext";
import { Navbar } from "@/components/Navbar";
import { CartDrawer } from "@/components/CartDrawer";

export const metadata: Metadata = {
  title: "Twiggy + Genie — Pan-India AI Food Ordering Ecosystem",
  description:
    "MCP-powered intelligent Indian food ordering platform with verified allergen, dietary, budget, and confirmation guardrails.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen overflow-x-hidden font-sans antialiased selection:bg-orange-200 selection:text-stone-950">
        <AppProvider>
          <Navbar />
          <CartDrawer />
          <main className="mx-auto max-w-7xl px-3 py-5 sm:px-6 sm:py-7">{children}</main>
        </AppProvider>
      </body>
    </html>
  );
}
