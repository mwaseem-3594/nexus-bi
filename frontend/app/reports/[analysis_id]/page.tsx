"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  BarChart3,
  CheckCircle2,
  FileText,
  Loader2,
  MessageSquare,
  RefreshCw,
  TrendingUp,
} from "lucide-react";

import { apiDownload, apiRequest } from "../../../lib/api";
import { useAuth } from "../../../lib/auth-context";

interface AskNexusResponse {
  analysis_id: string;
  question: string;
  answered: boolean;
  answer: string;
  evidence: string[];
}

interface ExecutiveSummary {
  summary: string;
  total_orders: number;
  net_revenue: number;
  gross_profit: number;
  profit_margin_percentage: number | null;
  average_order_value: number | null;
}

interface RevenuePerformance {
  currency: string;
  sales_revenue: number;
  sales_discount: number;
  net_revenue: number;
  gross_returns: number;
  net_returns: number;
  net_cogs: number;
  gross_profit: number;
  profit_margin_percentage: number | null;
  return_rate_percentage: number | null;
  discount_rate_percentage: number | null;
}

interface SalesMetrics {
  transaction_line_count: number;
  sales_line_count: number;
  return_line_count: number;
  total_orders: number;
  quantity_sold: number;
  quantity_returned: number;
  net_quantity_sold: number;
  average_order_value: number | null;
}

interface ProductProfitability {
  product_id: string;
  product_name: string;
  currency: string;
  sales_line_count: number;
  return_line_count: number;
  quantity_sold: number;
  quantity_returned: number;
  sales_gross: number;
  sales_discount: number;
  sales_revenue: number;
  gross_returns: number;
  return_discount: number;
  net_returns: number;
  net_revenue: number;
  sales_cogs: number;
  restocked_return_cost: number;
  net_cogs: number;
  gross_profit: number;
  gross_profit_margin_percentage: number | null;
}

interface CategoryProfitability {
  category: string;
  currency: string;
  sales_line_count: number;
  return_line_count: number;
  quantity_sold: number;
  quantity_returned: number;
  sales_gross: number;
  sales_discount: number;
  sales_revenue: number;
  gross_returns: number;
  return_discount: number;
  net_returns: number;
  net_revenue: number;
  sales_cogs: number;
  restocked_return_cost: number;
  net_cogs: number;
  gross_profit: number;
  gross_profit_margin_percentage: number | null;
}

interface BusinessInsight {
  type: string;
  title: string;
  message: string;
  value: number;
  evidence: Record<string, unknown> | null;
  recommendation: string | null;
}

interface QualityIssue {
  severity: "error" | "warning";
  code: string;
  message: string;
  count: number;
  column_name: string | null;
}

interface DataQuality {
  status: "passed" | "warning" | "failed";
  row_count: number;
  column_count: number;
  missing_value_count: number;
  duplicate_row_count: number;
  issues: QualityIssue[];
}

interface BusinessPerformanceReport {
  status: "success";
  report_type: "business_performance";
  report_title: string;
  analysis_id: string;
  dataset_id: string | null;
  source_filename: string;
  generated_at: string;
  executive_summary: ExecutiveSummary;
  revenue_profit_performance: RevenuePerformance;
  sales_order_metrics: SalesMetrics;
  product_profitability: ProductProfitability[];
  category_profitability: CategoryProfitability[];
  business_insights: BusinessInsight[];
  data_quality: DataQuality;
}

function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â";
  }

  return value.toLocaleString("en-PK", {
    maximumFractionDigits: 2,
  });
}

function formatMoney(
  value: number | null | undefined,
  currency: string
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â";
  }

  return `${currency} ${formatNumber(value)}`;
}

function formatPercentage(value: number | null): string {
  if (value === null || !Number.isFinite(value)) return "ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â";

  return `${formatNumber(value)}%`;
}

function formatDate(value: string): string {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â";

  return new Intl.DateTimeFormat("en-PK", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function MetricCard({
  title,
  value,
  description,
}: {
  title: string;
  value: string;
  description?: string;
}) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
      <p className="text-sm text-slate-400">{title}</p>
      <p className="mt-2 text-2xl font-semibold tracking-tight text-white">
        {value}
      </p>
      {description && (
        <p className="mt-1 text-xs text-slate-500">{description}</p>
      )}
    </div>
  );
}

function BusinessPerformanceReportContent() {
  const router = useRouter();
  const params = useParams<{ analysis_id: string }>();
  const analysisId = params.analysis_id;

  const { accessToken, isLoading: isAuthLoading } = useAuth();

  const [report, setReport] = useState<BusinessPerformanceReport | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isDownloading, setIsDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const [askQuestion, setAskQuestion] = useState("");
  const [askResponse, setAskResponse] = useState<AskNexusResponse | null>(null);
  const [isAsking, setIsAsking] = useState(false);
  const [askError, setAskError] = useState<string | null>(null);

  const loadReport = useCallback(async (token: string) => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await apiRequest<BusinessPerformanceReport>(
        `/api/v1/reports/${encodeURIComponent(analysisId)}`,
        { accessToken: token }
      );

      setReport(response);
    } catch (err) {
      setReport(null);
      setError(
        err instanceof Error
          ? err.message
          : "Could not generate the business performance report."
      );
    } finally {
      setIsLoading(false);
    }
  }, [analysisId]);
  const handleDownloadPdf = async () => {
  if (!accessToken || !report || isDownloading) return;

  setIsDownloading(true);
  setDownloadError(null);

  try {
    const blob = await apiDownload(
      `/api/v1/reports/${encodeURIComponent(analysisId)}/pdf`,
      accessToken
    );

    const rawName = report.source_filename || `nexus-bi-${analysisId}`;

    const safeBaseName =
      rawName
        .replace(/\.[^/.]+$/, "")
        .replace(/[^a-zA-Z0-9_-]+/g, "-")
        .replace(/^-+|-+$/g, "") || `nexus-bi-${analysisId}`;

    const blobUrl = window.URL.createObjectURL(blob);
    const anchor = document.createElement("a");

    anchor.href = blobUrl;
    anchor.download = `${safeBaseName}-business-performance-report.pdf`;

    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();

    window.setTimeout(() => {
      window.URL.revokeObjectURL(blobUrl);
    }, 1000);
  } catch (err) {
    setDownloadError(
      err instanceof Error ? err.message : "Could not download the PDF report."
    );
  } finally {
    setIsDownloading(false);
  }
};
  useEffect(() => {
    if (isAuthLoading) return;

    if (!accessToken) {
      router.replace("/login");
      return;
    }

    const timeoutId = window.setTimeout(() => {
      void loadReport(accessToken);
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [accessToken, isAuthLoading, loadReport, router]);

  if (isAuthLoading || !accessToken) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-300">
        <Loader2 className="mr-3 h-5 w-5 animate-spin" />
        Checking your session...
      </main>
    );
  }

  if (isLoading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-300">
        <Loader2 className="mr-3 h-5 w-5 animate-spin" />
        Generating business report...
      </main>
    );
  }

  if (error || !report) {
    return (
      <main className="min-h-screen bg-slate-950 px-4 py-10 text-slate-100 sm:px-6">
        <div className="mx-auto max-w-3xl">
          <Link
            href="/reports"
            className="mb-8 inline-flex items-center gap-2 text-sm text-slate-400 hover:text-white"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Reports
          </Link>

          <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-6">
            <AlertCircle className="h-8 w-8 text-red-300" />

            <h1 className="mt-4 text-xl font-semibold">
              Report unavailable
            </h1>

            <p className="mt-2 text-sm leading-6 text-red-200">
              {error || "The requested report could not be loaded."}
            </p>

              <Link
                href="/reports"
                className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200 hover:bg-slate-800"
              >
                View analysis history
              </Link>
            </div>
          </div>
      </main>
    );
  }

  const summary = report.executive_summary;
  const revenue = report.revenue_profit_performance;
  const sales = report.sales_order_metrics;
  const quality = report.data_quality;
  const currency = revenue.currency;

  return (
    <main className="min-h-screen bg-slate-950 px-4 py-8 text-slate-100 sm:px-6 lg:px-10">
      <div className="mx-auto max-w-7xl">
        <header className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <Link
              href="/reports"
              className="mb-4 inline-flex items-center gap-2 text-sm text-slate-400 hover:text-white"
            >
              <ArrowLeft className="h-4 w-4" />
              Back to Reports
            </Link>

            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-cyan-400/10 p-3 text-cyan-300">
                <FileText className="h-6 w-6" />
              </div>

              <div>
                <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
                  {report.report_title}
                </h1>
                <p className="mt-1 text-sm text-slate-400">
                  {report.source_filename}
                </p>
              </div>
            </div>
          </div>

          <div className="flex flex-col items-start gap-3 sm:items-end">
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={handleDownloadPdf}
                disabled={isDownloading}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-cyan-500 px-4 py-2.5 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {isDownloading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <FileText className="h-4 w-4" />
                )}
                {isDownloading ? "Preparing PDF..." : "Download PDF"}
              </button>

              <button
                type="button"
                onClick={() => void loadReport(accessToken)}
                className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm font-medium text-slate-200 hover:bg-slate-800"
              >
                <RefreshCw className="h-4 w-4" />
                Refresh report
              </button>
            </div>

            {downloadError && (
              <p className="max-w-sm text-sm text-red-300">
                {downloadError}
              </p>
            )}
          </div>
        </header>

        <section className="mb-8 rounded-2xl border border-slate-800 bg-slate-900/70 p-5 sm:p-7">
          <div className="flex items-center gap-2 text-sm font-medium text-emerald-300">
            <CheckCircle2 className="h-4 w-4" />
            Report generated successfully
          </div>

          <p className="mt-4 text-lg leading-8 text-slate-200">
            {summary.summary}
          </p>

          <div className="mt-5 flex flex-wrap gap-x-6 gap-y-2 text-xs text-slate-500">
            <span>Generated: {formatDate(report.generated_at)}</span>
            <span>Analysis ID: {report.analysis_id}</span>
          </div>
        </section>

        <section className="mb-10">
          <div className="mb-4 flex items-center gap-2">
            <TrendingUp className="h-5 w-5 text-cyan-300" />
            <h2 className="text-xl font-semibold">Executive Summary</h2>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard
              title="Net Revenue"
              value={formatMoney(summary.net_revenue, currency)}
              description="Revenue after returns"
            />

            <MetricCard
              title="Gross Profit"
              value={formatMoney(summary.gross_profit, currency)}
              description="Profit after net cost of goods"
            />

            <MetricCard
              title="Profit Margin"
              value={formatPercentage(summary.profit_margin_percentage)}
              description="Gross profit margin"
            />

            <MetricCard
              title="Total Orders"
              value={formatNumber(summary.total_orders)}
              description="Orders in the analysis"
            />
          </div>
        </section>

        <section className="mb-10">
          <h2 className="mb-4 text-xl font-semibold">
            Revenue and Profit Performance
          </h2>

          <div className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/70">
            <div className="divide-y divide-slate-800">
              {[
                ["Sales Revenue", revenue.sales_revenue],
                ["Sales Discount", revenue.sales_discount],
                ["Net Revenue", revenue.net_revenue],
                ["Gross Returns", revenue.gross_returns],
                ["Net Returns", revenue.net_returns],
                ["Net Cost of Goods Sold", revenue.net_cogs],
                ["Gross Profit", revenue.gross_profit],
              ].map(([label, value]) => (
                <div
                  key={String(label)}
                  className="flex items-center justify-between gap-4 px-5 py-4"
                >
                  <span className="text-sm text-slate-300">{label}</span>
                  <span className="text-sm font-semibold tabular-nums text-white">
                    {formatMoney(Number(value), currency)}
                  </span>
                </div>
              ))}
            </div>

            <div className="grid gap-4 border-t border-slate-800 bg-slate-950/40 p-5 sm:grid-cols-3">
              <MetricCard
                title="Profit Margin"
                value={formatPercentage(revenue.profit_margin_percentage)}
              />
              <MetricCard
                title="Return Rate"
                value={formatPercentage(revenue.return_rate_percentage)}
              />
              <MetricCard
                title="Discount Rate"
                value={formatPercentage(revenue.discount_rate_percentage)}
              />
            </div>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="mb-4 text-xl font-semibold">
            Sales and Order Metrics
          </h2>

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard
              title="Transaction Lines"
              value={formatNumber(sales.transaction_line_count)}
            />
            <MetricCard
              title="Sales Lines"
              value={formatNumber(sales.sales_line_count)}
            />
            <MetricCard
              title="Return Lines"
              value={formatNumber(sales.return_line_count)}
            />
            <MetricCard
              title="Average Order Value"
              value={formatMoney(sales.average_order_value, currency)}
            />
            <MetricCard
              title="Quantity Sold"
              value={formatNumber(sales.quantity_sold)}
            />
            <MetricCard
              title="Quantity Returned"
              value={formatNumber(sales.quantity_returned)}
            />
            <MetricCard
              title="Net Quantity Sold"
              value={formatNumber(sales.net_quantity_sold)}
            />
            <MetricCard
              title="Total Orders"
              value={formatNumber(sales.total_orders)}
            />
          </div>
        </section>

        <section className="mb-10">
          <h2 className="mb-4 text-xl font-semibold">
            Product Profitability
          </h2>

          <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/70">
            {report.product_profitability.length === 0 ? (
              <p className="p-6 text-sm text-slate-400">
                No product profitability data is available.
              </p>
            ) : (
              <table className="w-full min-w-[850px] text-left text-sm">
                <thead className="bg-slate-950/60 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-5 py-4">Product</th>
                    <th className="px-5 py-4">Quantity sold</th>
                    <th className="px-5 py-4">Net revenue</th>
                    <th className="px-5 py-4">Net COGS</th>
                    <th className="px-5 py-4">Gross profit</th>
                    <th className="px-5 py-4">Margin</th>
                  </tr>
                </thead>

                <tbody className="divide-y divide-slate-800">
                  {[...report.product_profitability]
                    .sort((a, b) => b.gross_profit - a.gross_profit)
                    .map((product) => (
                    <tr
                      key={product.product_id}
                      className="hover:bg-slate-800/40"
                    >
                      <td className="px-5 py-4">
                        <div className="font-medium text-slate-200">
                          {product.product_name}
                        </div>
                        <div className="mt-1 text-xs text-slate-500">
                          {product.product_id}
                        </div>
                      </td>
                      <td className="px-5 py-4 tabular-nums text-slate-300">
                        {formatNumber(product.quantity_sold)}
                      </td>
                      <td className="px-5 py-4 tabular-nums text-slate-300">
                        {formatMoney(product.net_revenue, product.currency)}
                      </td>
                      <td className="px-5 py-4 tabular-nums text-slate-300">
                        {formatMoney(product.net_cogs, product.currency)}
                      </td>
                      <td className="px-5 py-4 tabular-nums text-slate-200">
                        {formatMoney(product.gross_profit, product.currency)}
                      </td>
                      <td className="px-5 py-4 tabular-nums text-cyan-300">
                        {formatPercentage(
                          product.gross_profit_margin_percentage
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </section>

        <section className="mb-10">
          <h2 className="mb-4 text-xl font-semibold">
            Category Profitability
          </h2>

          <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/70">
            {report.category_profitability.length === 0 ? (
              <p className="p-6 text-sm text-slate-400">
                No category profitability data is available.
              </p>
            ) : (
              <table className="w-full min-w-[750px] text-left text-sm">
                <thead className="bg-slate-950/60 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-5 py-4">Category</th>
                    <th className="px-5 py-4">Quantity sold</th>
                    <th className="px-5 py-4">Net revenue</th>
                    <th className="px-5 py-4">Gross profit</th>
                    <th className="px-5 py-4">Margin</th>
                  </tr>
                </thead>

                <tbody className="divide-y divide-slate-800">
                  {report.category_profitability.map((category) => (
                    <tr
                      key={category.category}
                      className="hover:bg-slate-800/40"
                    >
                      <td className="px-5 py-4 font-medium text-slate-200">
                        {category.category}
                      </td>
                      <td className="px-5 py-4 tabular-nums text-slate-300">
                        {formatNumber(category.quantity_sold)}
                      </td>
                      <td className="px-5 py-4 tabular-nums text-slate-300">
                        {formatMoney(category.net_revenue, category.currency)}
                      </td>
                      <td className="px-5 py-4 tabular-nums text-slate-200">
                        {formatMoney(category.gross_profit, category.currency)}
                      </td>
                      <td className="px-5 py-4 tabular-nums text-cyan-300">
                        {formatPercentage(
                          category.gross_profit_margin_percentage
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </section>

        <section className="mb-10">
          <div className="mb-4 flex items-center gap-2">
            <BarChart3 className="h-5 w-5 text-cyan-300" />
            <h2 className="text-xl font-semibold">Business Insights</h2>
          </div>

          {report.business_insights.length === 0 ? (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 text-sm text-slate-400">
              No business insights were generated for this analysis.
            </div>
          ) : (
            <div className="grid gap-4 lg:grid-cols-2">
              {report.business_insights.map((insight, index) => (
                <article
                  key={`${insight.type}-${index}`}
                  className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5"
                >
                  <div className="mb-3 flex items-center justify-between gap-3">
                    <h3 className="font-semibold text-slate-100">
                      {insight.title}
                    </h3>
                    <span className="rounded-lg bg-cyan-400/10 px-2.5 py-1 text-xs text-cyan-300">
                      {insight.type.replaceAll("_", " ")}
                    </span>
                  </div>

                  <p className="text-sm leading-6 text-slate-300">
                    {insight.message}
                  </p>

                  <p className="mt-3 text-xs text-slate-500">
                    Measured value: {formatNumber(insight.value)}
                  </p>

                  {insight.recommendation && (
                    <div className="mt-4 rounded-xl border border-cyan-500/20 bg-cyan-500/5 p-3">
                      <p className="text-xs font-semibold uppercase tracking-wide text-cyan-300">
                        Recommendation
                      </p>
                      <p className="mt-1 text-sm leading-6 text-slate-300">
                        {insight.recommendation}
                      </p>
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}
        </section>

        <section className="mb-10">
          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5 sm:p-7">
            <div className="mb-5 flex items-center gap-3">
              <span className="rounded-xl bg-cyan-400/10 p-2">
                <MessageSquare className="h-5 w-5 text-cyan-300" />
              </span>
              <div>
                <h2 className="text-xl font-semibold text-slate-100">
                  Ask Nexus
                </h2>
                <p className="mt-1 text-sm text-slate-400">
                  Ask questions about the metrics and insights in this saved analysis.
                </p>
              </div>
            </div>

            <form
              onSubmit={async (event) => {
                event.preventDefault();
                const question = askQuestion.trim();

                if (!accessToken || question.length < 2 || isAsking) {
                  return;
                }

                setIsAsking(true);
                setAskError(null);
                setAskResponse(null);

                try {
                  const response = await apiRequest<AskNexusResponse>(
                    `/api/v1/ask-nexus/${encodeURIComponent(analysisId)}/ask`,
                    {
                      method: "POST",
                      accessToken,
                      body: JSON.stringify({ question }),
                    }
                  );

                  setAskResponse(response);
                } catch (err) {
                  setAskError(
                    err instanceof Error
                      ? err.message
                      : "Could not get an answer from Ask Nexus."
                  );
                } finally {
                  setIsAsking(false);
                }
              }}
            >
              <label
                htmlFor="ask-nexus-question"
                className="mb-2 block text-sm font-medium text-slate-200"
              >
                Your question
              </label>

              <textarea
                id="ask-nexus-question"
                value={askQuestion}
                onChange={(event) => setAskQuestion(event.target.value)}
                maxLength={500}
                minLength={2}
                required
                rows={3}
                placeholder="Example: Which product generated the highest gross profit?"
                className="w-full resize-y rounded-xl border border-slate-700 bg-slate-950/70 px-4 py-3 text-sm text-slate-100 outline-none transition placeholder:text-slate-500 focus:border-cyan-400 focus:ring-2 focus:ring-cyan-400/20"
              />

              <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
                <p className="text-xs text-slate-500">
                  {askQuestion.length}/500 characters
                </p>

                <button
                  type="submit"
                  disabled={
                    !accessToken ||
                    isAsking ||
                    askQuestion.trim().length < 2
                  }
                  className="inline-flex items-center gap-2 rounded-xl bg-cyan-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-cyan-400 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {isAsking ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Thinking...
                    </>
                  ) : (
                    <>
                      <MessageSquare className="h-4 w-4" />
                      Ask Nexus
                    </>
                  )}
                </button>
              </div>
            </form>

            {askError && (
              <div
                role="alert"
                className="mt-5 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300"
              >
                {askError}
              </div>
            )}

            {askResponse && (
              <div
                aria-live="polite"
                className="mt-5 rounded-xl border border-slate-700 bg-slate-950/60 p-4 sm:p-5"
              >
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-cyan-300">
                  {askResponse.answered ? "Answer" : "Not supported yet"}
                </p>

                <p className="whitespace-pre-wrap text-sm leading-7 text-slate-200">
                  {askResponse.answer}
                </p>

                {askResponse.evidence.length > 0 && (
                  <div className="mt-5 border-t border-slate-800 pt-4">
                    <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Supporting evidence
                    </h3>
                    <ul className="list-inside list-disc space-y-2 text-sm leading-6 text-slate-300">
                      {askResponse.evidence.map((item, index) => (
                        <li key={`${index}-${item}`}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        </section>

        <section className="mb-10">
          <h2 className="mb-4 text-xl font-semibold">
            Data Quality Summary
          </h2>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5 sm:p-7">
            <div className="mb-5 flex items-center gap-3">
              <span
                className={`rounded-full px-3 py-1 text-xs font-semibold ${
                  quality.status === "passed"
                    ? "bg-emerald-400/10 text-emerald-300"
                    : quality.status === "warning"
                      ? "bg-amber-400/10 text-amber-300"
                      : "bg-red-400/10 text-red-300"
                }`}
              >
                {quality.status.toUpperCase()}
              </span>

              <span className="text-sm text-slate-400">
                Dataset quality assessment
              </span>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <MetricCard
                title="Rows"
                value={formatNumber(quality.row_count)}
              />
              <MetricCard
                title="Columns"
                value={formatNumber(quality.column_count)}
              />
              <MetricCard
                title="Missing Values"
                value={formatNumber(quality.missing_value_count)}
              />
              <MetricCard
                title="Duplicate Rows"
                value={formatNumber(quality.duplicate_row_count)}
              />
            </div>

            <div className="mt-6">
              <h3 className="mb-3 font-semibold text-slate-200">
                Quality Issues
              </h3>

              {quality.issues.length === 0 ? (
                <p className="text-sm text-slate-400">
                  No data quality issues were reported.
                </p>
              ) : (
                <div className="space-y-3">
                  {quality.issues.map((issue, index) => (
                    <div
                      key={`${issue.code}-${index}`}
                      className="rounded-xl border border-slate-800 bg-slate-950/50 p-4"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-medium text-slate-200">
                          {issue.message}
                        </span>

                        <span
                          className={`rounded-full px-2.5 py-1 text-xs ${
                            issue.severity === "error"
                              ? "bg-red-400/10 text-red-300"
                              : "bg-amber-400/10 text-amber-300"
                          }`}
                        >
                          {issue.severity}
                        </span>
                      </div>

                      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
                        <span>Code: {issue.code}</span>
                        <span>Count: {formatNumber(issue.count)}</span>
                        {issue.column_name && (
                          <span>Column: {issue.column_name}</span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </section>

        <footer className="border-t border-slate-800 py-5 text-xs text-slate-500">
          Nexus BI ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· Business Performance Report ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· Generated from saved
          analysis data.
        </footer>
      </div>
    </main>
  );
}

export default function BusinessPerformanceReportPage() {
  return (
    <Suspense
      fallback={
        <main className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-300">
          <Loader2 className="mr-3 h-5 w-5 animate-spin" />
          Loading report...
        </main>
      }
    >
      <BusinessPerformanceReportContent />
    </Suspense>
  );
}
