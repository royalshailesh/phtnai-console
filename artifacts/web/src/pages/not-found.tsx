import { Link } from "wouter";
import { AlertCircle } from "lucide-react";

export default function NotFound() {
  return (
    <div className="min-h-screen w-full flex items-center justify-center bg-white text-slate-900 font-sans px-6">
      <div className="w-full max-w-md text-center space-y-6">
        <div className="text-[13px] uppercase tracking-[0.22em] text-slate-900 font-semibold flex items-center justify-center gap-2">
          <AlertCircle className="h-3.5 w-3.5" /> Not Found
        </div>
        <h1 className="text-6xl font-bold tracking-tight">404</h1>
        <p className="text-sm text-slate-600 leading-relaxed">
          The page you're looking for doesn't exist in this console.
        </p>
        <Link href="/">
          <span className="inline-block mt-4 px-6 h-11 leading-[44px] rounded-sm bg-slate-900 text-white hover:bg-slate-800 font-semibold uppercase tracking-wider text-sm cursor-pointer">
            Back to Workflow →
          </span>
        </Link>
      </div>
    </div>
  );
}
