
"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  BarChart3,
  FileText,
  Loader2,
  RefreshCw,
} from "lucide-react";

import { apiRequest } from "../../lib/api";
import { useAuth } from "../../lib/auth-context";

interface ApiResponse<T> {
  status: string;
  message: string;
  data: T;
}

interface AnalysisItem {
  analysis_id: string;
  dataset_id: string | null;
  source_filename: string;
  file_size_bytes: number | null;
  status: "success" | "failed";
  error_message: string | null;
  created_at: string | null;
  report_available: boolean;
  report_unavailable_reason: string | null;
}

interface AnalysisHistoryData {
  analyses: AnalysisItem[];
}

function formatDate(value: string | null): string {
  if (!value) return "—";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "—";

  return new Intl.DateTimeFormat("en-PK", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function formatBytes(bytes: number | null): string {
  if (bytes === null || !Number.isFinite(bytes) || bytes < 0) {
    return "—";
  }

  if (bytes < 1024) return `${bytes} B`;

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function ReportsPage() {
  const router = useRouter();
  const { accessToken, isLoading: isAuthLoading } = useAuth();

  const [analyses, setAnalyses] = useState<AnalysisItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalyses = useCallback(async (token: string) => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await apiRequest<ApiResponse<AnalysisHistoryData>>(
        "/api/v1/datasets/analysis-history?page=1&page_size=50",
        { accessToken: token }
      );

      setAnalyses(response.data.analyses ?? []);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not load analysis history."
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (isAuthLoading) return;

    if (!accessToken) {
      router.replace("/login");
      return;
    }

    const timeoutId = window.setTimeout(() => {
      void loadAnalyses(accessToken);
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [accessToken, isAuthLoading, loadAnalyses, router]);

  if (isAuthLoading || !accessToken) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-300">
        <Loader2 className="mr-3 h-5 w-5 animate-spin" />
        Checking your session...
      </main>
    );
  }

  const successfulAnalyses = analyses.filter(
    (item) => item.status === "success"
  ).length;

  const availableReports = analyses.filter(
    (item) => item.report_available
  ).length;

  return (
    <main className="min-h-screen bg-slate-950 px-4 py-8 text-slate-100 sm:px-6 lg:px-10">
      <div className="mx-auto max-w-7xl">
        <header className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <Link
              href="/"
              className="mb-3 inline-flex items-center gap-2 text-sm text-slate-400 hover:text-white"
            >
              <ArrowLeft className="h-4 w-4" />
              Back to Dashboard
            </Link>

            <h1 className="text-3xl font-semibold tracking-tight">
              Business Reports
            </h1>

            <p className="mt-2 text-sm text-slate-400">
              Generate business performance reports from your saved analyses.
            </p>
          </div>

          <button
            type="button"
            onClick={() => void loadAnalyses(accessToken)}
            disabled={isLoading}
            className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm font-medium text-slate-200 hover:bg-slate-800 disabled:opacity-50"
          >
            <RefreshCw
              className={`h-4 w-4 ${isLoading ? "animate-spin" : ""}`}
            />
            Refresh
          </button>
        </header>

        {/* Summary cards */}
        <section className="mb-6 grid gap-4 sm:grid-cols-3">
          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-cyan-400/10 p-3 text-cyan-300">
                <FileText className="h-5 w-5" />
              </div>

              <div>
                <p className="text-sm text-slate-400">Saved analyses</p>
                <p className="text-2xl font-semibold tabular-nums">
                  {analyses.length}
                </p>
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-emerald-400/10 p-3 text-emerald-300">
                <BarChart3 className="h-5 w-5" />
              </div>

              <div>
                <p className="text-sm text-slate-400">
                  Successful analyses
                </p>
                <p className="text-2xl font-semibold tabular-nums">
                  {successfulAnalyses}
                </p>
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-cyan-400/10 p-3 text-cyan-300">
                <FileText className="h-5 w-5" />
              </div>

              <div>
                <p className="text-sm text-slate-400">Available reports</p>
                <p className="text-2xl font-semibold tabular-nums">
                  {availableReports}
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* Error message */}
        {error && (
          <div
            role="alert"
            className="mb-5 flex items-start gap-3 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-200"
          >
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
            {error}
          </div>
        )}

        {/* Analysis history */}
        <section className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/70">
          <div className="border-b border-slate-800 px-5 py-5 sm:px-7">
            <h2 className="text-lg font-semibold">Analysis history</h2>

            <p className="mt-1 text-sm text-slate-400">
              View reports generated from eligible retail analyses.
            </p>
          </div>

          {isLoading ? (
            <div className="flex items-center justify-center gap-3 px-6 py-16 text-sm text-slate-400">
              <Loader2 className="h-5 w-5 animate-spin" />
              Loading analysis history...
            </div>
          ) : analyses.length === 0 ? (
            <div className="px-6 py-16 text-center">
              <FileText className="mx-auto h-10 w-10 text-slate-600" />

              <h3 className="mt-4 font-medium text-slate-200">
                No saved analyses
              </h3>

              <p className="mt-1 text-sm text-slate-400">
                Analyse a dataset first. Your saved analyses will appear here.
              </p>

              <Link
                href="/datasets"
                className="mt-5 inline-flex rounded-lg bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
              >
                Open datasets
              </Link>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[1100px] text-left text-sm">
                <thead className="bg-slate-950/60 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-6 py-4 font-medium">Dataset</th>
                    <th className="px-6 py-4 font-medium">Analysis ID</th>
                    <th className="px-6 py-4 font-medium">File size</th>
                    <th className="px-6 py-4 font-medium">Date</th>
                    <th className="px-6 py-4 font-medium">
                      Analysis status
                    </th>
                    <th className="px-6 py-4 font-medium">
                      Report availability
                    </th>
                    <th className="px-6 py-4 text-right font-medium">
                      Action
                    </th>
                  </tr>
                </thead>

                <tbody className="divide-y divide-slate-800">
                  {analyses.map((analysis) => (
                    <tr
                      key={analysis.analysis_id}
                      className="transition hover:bg-slate-800/40"
                    >
                      {/* Dataset */}
                      <td className="px-6 py-4">
                        <div className="font-medium text-slate-200">
                          {analysis.source_filename}
                        </div>
                      </td>

                      {/* Analysis ID */}
                      <td className="px-6 py-4">
                        <span
                          className="font-mono text-xs text-slate-400"
                          title={analysis.analysis_id}
                        >
                          {analysis.analysis_id}
                        </span>
                      </td>

                      {/* File size */}
                      <td className="px-6 py-4 text-slate-300">
                        {formatBytes(analysis.file_size_bytes)}
                      </td>

                      {/* Date */}
                      <td className="px-6 py-4 text-slate-400">
                        {formatDate(analysis.created_at)}
                      </td>

                      {/* Analysis status */}
                      <td className="px-6 py-4">
                        <span
                          className={`rounded-full px-2.5 py-1 text-xs font-medium ${
                            analysis.status === "success"
                              ? "bg-emerald-400/10 text-emerald-300"
                              : "bg-red-400/10 text-red-300"
                          }`}
                        >
                          {analysis.status}
                        </span>
                      </td>

                      {/* Report availability */}
                      <td className="px-6 py-4">
                        {analysis.report_available ? (
                          <span className="rounded-full bg-emerald-400/10 px-2.5 py-1 text-xs font-medium text-emerald-300">
                            Available
                          </span>
                        ) : (
                          <span
                            className="text-xs text-slate-500"
                            title={
                              analysis.report_unavailable_reason ??
                              "Report unavailable."
                            }
                          >
                            Unavailable
                          </span>
                        )}
                      </td>

                      {/* Action */}
                      <td className="px-6 py-4 text-right">
                        {analysis.report_available ? (
                          <Link
                            href={`/reports/${encodeURIComponent(
                              analysis.analysis_id
                            )}`}
                            className="inline-flex items-center gap-2 rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-3 py-2 text-xs font-medium text-cyan-300 hover:bg-cyan-500/20"
                          >
                            View report
                          </Link>
                        ) : (
                          <span className="text-xs text-slate-500">
                            {analysis.status === "failed"
                              ? "Analysis failed"
                              : "Not eligible"}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="border-t border-slate-800 px-5 py-3 text-xs text-slate-500 sm:px-7">
            Showing up to 50 saved analyses.
          </div>
        </section>
      </div>
    </main>
  );
}
