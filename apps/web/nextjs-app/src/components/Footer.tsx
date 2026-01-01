"use client";

import React from "react";
import Link from "next/link";
import { BrandLogo } from "./BrandLogo";

export function Footer() {
  const currentYear = new Date().getFullYear();

  return (
    <footer className="relative border-t border-white/10 bg-[#060812]/80 backdrop-blur-sm">
      <div className="mx-auto max-w-6xl px-6 py-8">
        <div className="grid gap-8 md:grid-cols-3">
          {/* Brand Section */}
          <div className="space-y-4">
            <BrandLogo size="sm" variant="icon-text" href="/" />
            <p className="text-xs text-white/60 leading-relaxed max-w-xs">
              A computational operating system for geophysical investigations. 
              From field data to defensible reports—end to end.
            </p>
          </div>

          {/* Navigation */}
          <div className="space-y-4">
            <h3 className="text-sm font-semibold text-white/90">Navigation</h3>
            <nav className="flex flex-col gap-2 text-xs text-white/70">
              <Link href="/" className="hover:text-white transition-colors">
                Home
              </Link>
              <Link href="/projects" className="hover:text-white transition-colors">
                Projects
              </Link>
              <Link href="/runs" className="hover:text-white transition-colors">
                Runs
              </Link>
              <Link href="/physics" className="hover:text-white transition-colors">
                Physics
              </Link>
            </nav>
          </div>

          {/* Contact & Attribution */}
          <div className="space-y-4">
            <h3 className="text-sm font-semibold text-white/90">Contact</h3>
            <div className="flex flex-col gap-2 text-xs text-white/70">
              <div>
                <span className="text-white/50">Built by </span>
                <span className="text-white/90">Adewale Ogabi</span>
              </div>
              <div className="flex flex-col gap-1.5 mt-2">
                <a
                  href="https://www.linkedin.com/in/ogabiadewale/"
                  target="_blank"
                  rel="noreferrer noopener"
                  className="hover:text-white transition-colors flex items-center gap-1.5"
                >
                  <span>LinkedIn</span>
                  <svg
                    className="w-3 h-3"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth={2}
                      d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14"
                    />
                  </svg>
                </a>
                <EmailLink />
              </div>
            </div>
          </div>
        </div>

        <div className="mt-8 pt-6 border-t border-white/5 text-xs text-white/50 text-center">
          <p>© {currentYear} Geophysics OS. All rights reserved.</p>
        </div>
      </div>
    </footer>
  );
}

function EmailLink() {
  const email = "hello@adewaleogabi.info";
  const [copied, setCopied] = React.useState(false);

  const handleCopy = async (e: React.MouseEvent) => {
    e.preventDefault();
    try {
      await navigator.clipboard.writeText(email);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      // Fallback to mailto if clipboard fails
      window.location.href = `mailto:${email}`;
    }
  };

  return (
    <div className="flex items-center gap-1.5">
      <a
        href={`mailto:${email}`}
        className="hover:text-white transition-colors"
        onClick={(e) => {
          // Allow mailto to work, but also show copy option
        }}
      >
        Email
      </a>
      <button
        onClick={handleCopy}
        className="ml-1 text-white/50 hover:text-white/70 transition-colors"
        title="Copy email address"
        aria-label="Copy email address"
      >
        {copied ? (
          <svg className="w-3 h-3" fill="currentColor" viewBox="0 0 20 20">
            <path
              fillRule="evenodd"
              d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z"
              clipRule="evenodd"
            />
          </svg>
        ) : (
          <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"
            />
          </svg>
        )}
      </button>
    </div>
  );
}

