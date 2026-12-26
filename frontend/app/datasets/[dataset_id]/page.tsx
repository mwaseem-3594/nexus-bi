"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  BarChart3,
  CheckCircle2,
  Database,
  Loader2,
  Play,
  RefreshCw,
  TrendingUp,
} from "lucide-react";

import { apiRequest } from "../../../lib/api";
import { useAuth } from "../../../lib/auth-context";

// -----------------------------
// Backend response interfaces
// -----------------------------

interface NumericStatistics {
  min?: number | null;
  max?: number | null;
  mean?: number | null;
  median?: number | null;
  std?: number | null;
  q1?: number | null;
  q2?: number | null;
  q3?: number | null;
  iqr?: number | null;
  lower_bound?: number | null;
  upper_bound?: number | null;
  outlier_count?: number;
  outlier_percentage?: number;
  skewness?: number | null;
}

interface DatetimeStatistics {
  minimum_date?: string | null;
  maximum_date?: string | null;
}

interface ValueCount {
  value: string | number | boolean | null;
  count: number;
}

interface CategoryFrequency {
  value: string;
  count: number;
  percentage: number;
}

interface CategoricalAnalysis {
  unique_category_count: number;
  cardinality_ratio: number;
  is_high_cardinality: boolean;
  rare_category_count: number;
  most_frequent_categories: CategoryFrequency[];
  rare_categories: CategoryFrequency[];
}

interface ColumnProfile {
  column_name: string;
  data_type: string;
  business_role: string | null;
  missing_count: number;
  missing_percentage: number;
  unique_count: number;
  statistics: NumericStatistics | DatetimeStatistics | null;
  value_counts: ValueCount[] | null;
  top_values: ValueCount[] | null;
  categorical_analysis: CategoricalAnalysis | null;
}

interface DatasetProfile {
  row_count: number;
  column_count: number;
  duplicate_row_count: number;
  columns: ColumnProfile[];
}

interface QualityIssue {
  severity: string;
  code: string;
  message: string;
  count: number;
  column_name: string | null;
  row_numbers: number[];
}

interface DataQualityReport {
  status: string;
  row_count: number;
  column_count: number;
  missing_value_count: number;
  duplicate_row_count: number;
  issues: QualityIssue[];
}

interface ValidationIssue {
  code: string;
  message: string;
  count: number;
  row_numbers: number[];
}

interface DatasetValidation {
  status: string;
  row_count: number;
  error_count: number;
  warning_count: number;
  errors: ValidationIssue[];
  warnings: ValidationIssue[];
}

interface SalesMetrics {
  currency: string;
  transaction_line_count: number;
  sales_line_count: number;
  return_line_count: number;
  total_orders: number;
  quantity_sold: number;
  quantity_returned: number;
  net_quantity_sold: number;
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
  profit_margin_percentage: number | null;
  return_rate_percentage: number | null;
  discount_rate_percentage: number | null;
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

interface DailyRevenuePoint {
  date: string;
  net_revenue: number;
}

interface MonthlyRevenuePoint {
  month: string;
  net_revenue: number;
  previous_month_revenue: number | null;
  revenue_change: number | null;
  growth_percentage: number | null;
}

interface SalesGrowth {
  currency: string;
  daily_revenue: DailyRevenuePoint[];
  monthly_revenue: MonthlyRevenuePoint[];
  best_performing_month: {
    month: string;
    net_revenue: number;
  } | null;
}

interface BusinessInsight {
  type: string;
  title: string;
  message: string;
  value: number;
  evidence: Record<string, unknown> | null;
  recommendation: string | null;
}

interface DatasetAnalysisResponse {
  status: "success" | "failed";
  message: string;
  profile: DatasetProfile;
  data_quality: DataQualityReport | null;
  validation: DatasetValidation;
  metrics: SalesMetrics | null;
  product_profitability: ProductProfitability[] | null;
  category_profitability: CategoryProfitability[] | null;
  sales_growth: SalesGrowth | null;
  insights: BusinessInsight[] | null;
  file_name: string | null;
  file_size_bytes: number | null;
  dataset_id: string | null;
}

// -----------------------------
// Formatting helpers
// -----------------------------

function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";

  return new Intl.NumberFormat("en-PK", {
    maximumFractionDigits: 2,
  }).format(value);
}

function formatMoney(
  value: number | null | undefined,
  currency = "PKR"
): string {
  if (value === null || value === undefined) return "—";

  try {
    return new Intl.NumberFormat("en-PK", {
      style: "currency",
      currency,
      maximumFractionDigits: 2,
    }).format(value);
  } catch {
    return `${currency} ${formatNumber(value)}`;
  }
}

function formatPercentage(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return `${formatNumber(value)}%`;
}

function formatDate(value: string | null | undefined): string {
  if (!value) return "—";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return value;

  return new Intl.DateTimeFormat("en-PK", {
    dateStyle: "medium",
  }).format(date);
}

function formatMonth(value: string | null | undefined): string {
  if (!value) return "?";

  const match = /^(\d{4})-(\d{2})/.exec(value);
  if (!match) return value;

  const date = new Date(`${match[1]}-${match[2]}-01T12:00:00`);
  if (Number.isNaN(date.getTime())) return value;

  return new Intl.DateTimeFormat("en-PK", {
    month: "long",
    year: "numeric",
  }).format(date);
}

function isNumericStatistics(
  value: NumericStatistics | DatetimeStatistics | null
): value is NumericStatistics {
  return value !== null && "mean" in value;
}

// -----------------------------
// Reusable UI components
// -----------------------------

function StatCard({
  title,
  value,
  description,
}: {
  title: string;
  value: string;
  description?: string;
}) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
      <p className="text-sm text-slate-400">{title}</p>
      <p className="mt-2 text-2xl font-semibold text-white">{value}</p>
      {description && (
        <p className="mt-1 text-xs text-slate-500">{description}</p>
      )}
    </div>
  );
}

function Section({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5 sm:p-7">
      <div className="mb-5">
        <h2 className="text-lg font-semibold text-white">{title}</h2>
        {description && (
          <p className="mt-1 text-sm text-slate-400">{description}</p>
        )}
      </div>
      {children}
    </section>
  );
}

function IssueList({
  title,
  issues,
}: {
  title: string;
  issues: ValidationIssue[];
}) {
  return (
    <div>
      <h3 className="mb-3 font-medium text-slate-200">{title}</h3>

      {issues.length === 0 ? (
        <p className="text-sm text-slate-500">No issues found.</p>
      ) : (
        <div className="space-y-3">
          {issues.map((issue, index) => (
            <div
              key={`${issue.code}-${index}`}
              className="rounded-lg border border-slate-800 bg-slate-950/60 p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-medium text-slate-200">
                  {issue.code}
                </span>
                <span className="text-xs text-slate-400">
                  {issue.count} occurrence(s)
                </span>
              </div>

              <p className="mt-2 text-sm text-slate-400">
                {issue.message}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// -----------------------------
// Main analysis page
// -----------------------------

function DatasetAnalysisContent() {
  const params = useParams<{ dataset_id: string }>();
  const datasetId = params.dataset_id;

  const router = useRouter();
  const { accessToken, isLoading: isAuthLoading } = useAuth();

  const [result, setResult] =
    useState<DatasetAnalysisResponse | null>(null);

  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isAuthLoading && !accessToken) {
      router.replace("/login");
    }
  }, [accessToken, isAuthLoading, router]);

  // Run analysis only when the user clicks the button.
  async function handleAnalyze() {
    if (!accessToken || !datasetId) return;

    setIsAnalyzing(true);
    setError(null);

    try {
      const response = await apiRequest<DatasetAnalysisResponse>(
        `/api/v1/datasets/${encodeURIComponent(datasetId)}/analyze`,
        {
          method: "POST",
          accessToken,
        }
      );

      setResult(response);

      if (response.status === "failed") {
        setError(response.message);
      }
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Analysis failed.";

      if (/403|forbidden|permission|role/i.test(message)) {
        setError(
          "You do not have permission to run analysis. Please contact your organisation administrator. Analysis requires the admin or analyst role."
        );
      } else {
        setError(message);
      }
    } finally {
      setIsAnalyzing(false);
    }
  }

  if (isAuthLoading || !accessToken) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-300">
        <Loader2 className="mr-3 h-5 w-5 animate-spin" />
        Checking your session...
      </main>
    );
  }

  const metrics = result?.metrics;

  return (
    <main className="min-h-screen bg-slate-950 px-4 py-8 text-slate-100 sm:px-6 lg:px-10">
      <div className="mx-auto max-w-7xl">

        {/* Header */}
        <header className="mb-8">
          <Link
            href="/datasets"
            className="mb-5 inline-flex items-center gap-2 text-sm text-slate-400 hover:text-white"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to datasets
          </Link>

          <div className="flex flex-col justify-between gap-5 sm:flex-row sm:items-center">
            <div>
              <div className="mb-2 flex items-center gap-2 text-cyan-300">
                <Database className="h-5 w-5" />
                <span className="text-sm font-medium">Nexus BI</span>
              </div>

              <h1 className="text-3xl font-semibold tracking-tight">
                Dataset Analysis
              </h1>

              <p className="mt-2 break-all text-sm text-slate-400">
                Dataset ID: {datasetId}
              </p>

              {result?.file_name && (
                <p className="mt-1 text-sm text-slate-300">
                  File: {result.file_name}
                </p>
              )}
            </div>

            <button
              type="button"
              onClick={handleAnalyze}
              disabled={isAnalyzing}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-cyan-500 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isAnalyzing ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : result ? (
                <RefreshCw className="h-4 w-4" />
              ) : (
                <Play className="h-4 w-4" />
              )}

              {isAnalyzing
                ? "Analysing dataset..."
                : result
                  ? "Run Analysis Again"
                  : "Run Analysis"}
            </button>
          </div>
        </header>

        {/* Error or failed status */}
        {error && (
          <div
            role="alert"
            className="mb-6 flex items-start gap-3 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-200"
          >
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Initial state */}
        {!result && !isAnalyzing && (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 px-6 py-16 text-center">
            <BarChart3 className="mx-auto h-12 w-12 text-cyan-300" />

            <h2 className="mt-5 text-xl font-semibold text-white">
              Ready to analyse your dataset
            </h2>

            <p className="mx-auto mt-2 max-w-xl text-sm text-slate-400">
              Run the analysis to generate a dataset profile, data-quality
              report, validation results and business analytics when the
              uploaded data supports them.
            </p>

            <p className="mt-4 text-xs text-slate-500">
              Analysis starts only when you click Run Analysis.
            </p>
          </div>
        )}

        {/* Loading state */}
        {isAnalyzing && !result && (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 px-6 py-16 text-center">
            <Loader2 className="mx-auto h-10 w-10 animate-spin text-cyan-300" />
            <h2 className="mt-4 font-semibold text-white">
              Analysing your data
            </h2>
            <p className="mt-2 text-sm text-slate-400">
              Nexus BI is profiling and checking your dataset.
            </p>
          </div>
        )}

        {result && (
          <div className="space-y-8">

            {/* Analysis status */}
            <div className="flex items-start gap-3 rounded-xl border border-slate-800 bg-slate-900 p-4">
              {result.status === "success" ? (
                <CheckCircle2 className="h-5 w-5 text-emerald-400" />
              ) : (
                <AlertCircle className="h-5 w-5 text-red-400" />
              )}

              <div>
                <p className="font-medium text-white">
                  {result.status === "success"
                    ? "Analysis completed"
                    : "Analysis failed"}
                </p>
                <p className="mt-1 text-sm text-slate-400">
                  {result.message}
                </p>
              </div>
            </div>

            {/* Dataset overview */}
            <Section
              title="Dataset Overview"
              description="Basic information about your uploaded data."
            >
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <StatCard
                  title="Total Rows"
                  value={formatNumber(result.profile.row_count)}
                />
                <StatCard
                  title="Total Columns"
                  value={formatNumber(result.profile.column_count)}
                />
                <StatCard
                  title="Duplicate Rows"
                  value={formatNumber(result.profile.duplicate_row_count)}
                />
                <StatCard
                  title="File Size"
                  value={
                    result.file_size_bytes === null
                      ? "—"
                      : `${(result.file_size_bytes / 1024 / 1024).toFixed(2)} MB`
                  }
                />
              </div>
            </Section>

            {/* Data quality */}
            {result.data_quality && (
              <Section
                title="Data Quality"
                description="General data-quality checks for your dataset."
              >
                <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  <StatCard
                    title="Quality Status"
                    value={result.data_quality.status}
                  />
                  <StatCard
                    title="Missing Values"
                    value={formatNumber(
                      result.data_quality.missing_value_count
                    )}
                  />
                  <StatCard
                    title="Duplicate Rows"
                    value={formatNumber(
                      result.data_quality.duplicate_row_count
                    )}
                  />
                  <StatCard
                    title="Detected Issues"
                    value={formatNumber(result.data_quality.issues.length)}
                  />
                </div>

                {result.data_quality.issues.length === 0 ? (
                  <p className="text-sm text-emerald-300">
                    No data-quality issues were reported.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[600px] text-left text-sm">
                      <thead className="text-xs uppercase text-slate-500">
                        <tr>
                          <th className="px-3 py-3">Severity</th>
                          <th className="px-3 py-3">Issue</th>
                          <th className="px-3 py-3">Column</th>
                          <th className="px-3 py-3">Count</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800">
                        {result.data_quality.issues.map((issue, index) => (
                          <tr key={`${issue.code}-${index}`}>
                            <td className="px-3 py-3 text-slate-300">
                              {issue.severity}
                            </td>
                            <td className="px-3 py-3">
                              <p className="font-medium text-slate-200">
                                {issue.code}
                              </p>
                              <p className="mt-1 text-xs text-slate-400">
                                {issue.message}
                              </p>
                            </td>
                            <td className="px-3 py-3 text-slate-400">
                              {issue.column_name ?? "—"}
                            </td>
                            <td className="px-3 py-3 tabular-nums text-slate-300">
                              {formatNumber(issue.count)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Section>
            )}

            {/* Validation */}
            <Section
              title="Dataset Validation"
              description="Checks whether the dataset meets the retail data requirements."
            >
              <div className="mb-6 grid gap-4 sm:grid-cols-3">
                <StatCard
                  title="Validation Status"
                  value={result.validation.status}
                />
                <StatCard
                  title="Errors"
                  value={formatNumber(result.validation.error_count)}
                />
                <StatCard
                  title="Warnings"
                  value={formatNumber(result.validation.warning_count)}
                />
              </div>

              {result.validation.status === "not_applicable" && (
                <p className="mb-5 rounded-lg bg-slate-950/70 p-4 text-sm text-slate-400">
                  Retail validation was not applicable to this dataset.
                  General profiling and data-quality checks are still available.
                </p>
              )}

              <div className="grid gap-6 lg:grid-cols-2">
                <IssueList
                  title="Validation Errors"
                  issues={result.validation.errors}
                />
                <IssueList
                  title="Validation Warnings"
                  issues={result.validation.warnings}
                />
              </div>
            </Section>

            {/* Column profiling */}
            <Section
              title="Column Profiling"
              description="Statistics and information about each column."
            >
              <div className="overflow-x-auto">
                <table className="w-full min-w-[850px] text-left text-sm">
                  <thead className="bg-slate-950/60 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-3">Column</th>
                      <th className="px-3 py-3">Data Type</th>
                      <th className="px-3 py-3">Business Role</th>
                      <th className="px-3 py-3">Missing</th>
                      <th className="px-3 py-3">Unique</th>
                      <th className="px-3 py-3">Mean</th>
                      <th className="px-3 py-3">Min</th>
                      <th className="px-3 py-3">Max</th>
                      <th className="px-3 py-3">Outliers</th>
                    </tr>
                  </thead>

                  <tbody className="divide-y divide-slate-800">
                    {result.profile.columns.map((column) => {
                      const stats = column.statistics;
                      const numeric =
                        isNumericStatistics(stats) ? stats : null;

                      return (
                        <tr key={column.column_name}>
                          <td className="px-3 py-3 font-medium text-slate-200">
                            {column.column_name}
                          </td>
                          <td className="px-3 py-3 text-slate-400">
                            {column.data_type}
                          </td>
                          <td className="px-3 py-3 text-slate-400">
                            {column.business_role ?? "—"}
                          </td>
                          <td className="px-3 py-3 text-slate-300">
                            {formatNumber(column.missing_count)}
                            <span className="ml-1 text-xs text-slate-500">
                              ({formatPercentage(column.missing_percentage)})
                            </span>
                          </td>
                          <td className="px-3 py-3 text-slate-300">
                            {formatNumber(column.unique_count)}
                          </td>
                          <td className="px-3 py-3 text-slate-300">
                            {formatNumber(numeric?.mean)}
                          </td>
                          <td className="px-3 py-3 text-slate-300">
                            {formatNumber(numeric?.min)}
                          </td>
                          <td className="px-3 py-3 text-slate-300">
                            {formatNumber(numeric?.max)}
                          </td>
                          <td className="px-3 py-3 text-slate-300">
                            {formatNumber(numeric?.outlier_count)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <p className="mt-3 text-xs text-slate-500">
                Numeric statistics are shown where available. Other column
                types may have categorical or date statistics instead.
              </p>
            </Section>

            {/* Numeric statistics details */}
            <Section
              title="Detailed Column Statistics"
              description="Quartiles, distribution and outlier information for numeric columns."
            >
              <div className="space-y-4">
                {result.profile.columns
                  .filter((column) =>
                    isNumericStatistics(column.statistics)
                  )
                  .map((column) => {
                    const stats = column.statistics as NumericStatistics;

                    return (
                      <div
                        key={column.column_name}
                        className="rounded-xl border border-slate-800 bg-slate-950/50 p-4"
                      >
                        <h3 className="mb-4 font-medium text-white">
                          {column.column_name}
                        </h3>

                        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-6">
                          {[
                            ["Median", stats.median],
                            ["Standard Deviation", stats.std],
                            ["Q1", stats.q1],
                            ["Q2", stats.q2],
                            ["Q3", stats.q3],
                            ["IQR", stats.iqr],
                            ["Lower Bound", stats.lower_bound],
                            ["Upper Bound", stats.upper_bound],
                            ["Outlier Count", stats.outlier_count],
                            ["Outlier %", stats.outlier_percentage],
                            ["Skewness", stats.skewness],
                          ].map(([label, value]) => (
                            <div key={String(label)}>
                              <p className="text-xs text-slate-500">
                                {label}
                              </p>
                              <p className="mt-1 text-sm font-medium text-slate-200">
                                {label === "Outlier %"
                                  ? formatPercentage(value as number | null)
                                  : formatNumber(value as number | null)}
                              </p>
                            </div>
                          ))}
                        </div>
                      </div>
                    );
                  })}
              </div>
            </Section>

            {/* Retail sales metrics */}
            {metrics && (
              <>
                <Section
                  title="Business Performance"
                  description="Sales and financial KPIs calculated from your retail data."
                >
                  <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                    <StatCard
                      title="Net Revenue"
                      value={formatMoney(metrics.net_revenue, metrics.currency)}
                    />
                    <StatCard
                      title="Gross Profit"
                      value={formatMoney(metrics.gross_profit, metrics.currency)}
                    />
                    <StatCard
                      title="Total Orders"
                      value={formatNumber(metrics.total_orders)}
                    />
                    <StatCard
                      title="Average Order Value"
                      value={formatMoney(
                        metrics.average_order_value,
                        metrics.currency
                      )}
                    />
                    <StatCard
                      title="Profit Margin"
                      value={formatPercentage(
                        metrics.profit_margin_percentage
                      )}
                    />
                    <StatCard
                      title="Return Rate"
                      value={formatPercentage(
                        metrics.return_rate_percentage
                      )}
                    />
                    <StatCard
                      title="Discount Rate"
                      value={formatPercentage(
                        metrics.discount_rate_percentage
                      )}
                    />
                    <StatCard
                      title="Net Quantity Sold"
                      value={formatNumber(metrics.net_quantity_sold)}
                    />
                  </div>
                </Section>

                <Section
                  title="Revenue and Costs"
                  description="Breakdown of sales, returns and cost of goods sold."
                >
                  <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                    {[
                      ["Gross Sales", metrics.sales_gross],
                      ["Sales Discounts", metrics.sales_discount],
                      ["Sales Revenue", metrics.sales_revenue],
                      ["Gross Returns", metrics.gross_returns],
                      ["Net Returns", metrics.net_returns],
                      ["Net Cost of Goods Sold", metrics.net_cogs],
                    ].map(([label, value]) => (
                      <div
                        key={String(label)}
                        className="rounded-xl border border-slate-800 bg-slate-950/50 p-4"
                      >
                        <p className="text-sm text-slate-400">{label}</p>
                        <p className="mt-2 font-semibold text-white">
                          {formatMoney(value as number, metrics.currency)}
                        </p>
                      </div>
                    ))}
                  </div>
                </Section>
              </>
            )}

            {/* Monthly revenue */}
            {result.sales_growth && (
              <Section
                title="Revenue Growth"
                description="Daily and monthly revenue history."
              >
                {result.sales_growth.best_performing_month && (
                  <div className="mb-5 rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4">
                    <div className="flex items-center gap-2 text-emerald-300">
                      <TrendingUp className="h-5 w-5" />
                      <span className="text-sm font-medium">
                        Best Performing Month
                      </span>
                    </div>
                    <p className="mt-2 text-lg font-semibold text-white">
                      {formatMonth(
                        result.sales_growth.best_performing_month.month
                      )}
                    </p>
                    <p className="text-sm text-slate-300">
                      {formatMoney(
                        result.sales_growth.best_performing_month.net_revenue,
                        result.sales_growth.currency
                      )}
                    </p>
                  </div>
                )}

                <h3 className="mb-3 font-medium text-slate-200">
                  Daily Revenue (Latest 14 Days)
                </h3>

                <div className="mb-7 overflow-x-auto">
                  <table className="w-full min-w-[400px] text-left text-sm">
                    <thead className="text-xs uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-3">Date</th>
                        <th className="px-3 py-3">Net Revenue</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800">
                      {result.sales_growth.daily_revenue.slice(-14).map((item) => (
                        <tr key={item.date}>
                          <td className="px-3 py-3 text-slate-300">
                            {formatDate(item.date)}
                          </td>
                          <td className="px-3 py-3 text-slate-200">
                            {formatMoney(
                              item.net_revenue,
                              result.sales_growth!.currency
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <h3 className="mb-3 font-medium text-slate-200">
                  Monthly Revenue
                </h3>

                <div className="overflow-x-auto">
                  <table className="w-full min-w-[600px] text-left text-sm">
                    <thead className="text-xs uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-3">Month</th>
                        <th className="px-3 py-3">Revenue</th>
                        <th className="px-3 py-3">Previous Month</th>
                        <th className="px-3 py-3">Change</th>
                        <th className="px-3 py-3">Growth</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800">
                      {result.sales_growth.monthly_revenue.map((item) => (
                        <tr key={item.month}>
                          <td className="px-3 py-3 text-slate-300">
                            {formatMonth(item.month)}
                          </td>
                          <td className="px-3 py-3 text-slate-200">
                            {formatMoney(
                              item.net_revenue,
                              result.sales_growth!.currency
                            )}
                          </td>
                          <td className="px-3 py-3 text-slate-400">
                            {formatMoney(
                              item.previous_month_revenue,
                              result.sales_growth!.currency
                            )}
                          </td>
                          <td className="px-3 py-3 text-slate-300">
                            {formatMoney(
                              item.revenue_change,
                              result.sales_growth!.currency
                            )}
                          </td>
                          <td className="px-3 py-3 text-slate-300">
                            {formatPercentage(item.growth_percentage)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Section>
            )}

            {/* Product profitability */}
            {result.product_profitability && (
              <Section
                title="Product Profitability"
                description="Products ranked by their calculated gross profit."
              >
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[650px] text-left text-sm">
                    <thead className="text-xs uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-3">Product</th>
                        <th className="px-3 py-3">Revenue</th>
                        <th className="px-3 py-3">Cost</th>
                        <th className="px-3 py-3">Gross Profit</th>
                        <th className="px-3 py-3">Margin</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800">
                      {[...result.product_profitability]
                        .sort((a, b) => b.gross_profit - a.gross_profit)
                        .slice(0, 20)
                        .map((item) => (
                        <tr key={item.product_id}>
                          <td className="px-3 py-3">
                            <p className="font-medium text-slate-200">
                              {item.product_name}
                            </p>
                            <p className="text-xs text-slate-500">
                              {item.product_id}
                            </p>
                          </td>
                          <td className="px-3 py-3 text-slate-300">
                            {formatMoney(item.net_revenue, item.currency)}
                          </td>
                          <td className="px-3 py-3 text-slate-300">
                            {formatMoney(item.net_cogs, item.currency)}
                          </td>
                          <td className="px-3 py-3 text-slate-200">
                            {formatMoney(item.gross_profit, item.currency)}
                          </td>
                          <td className="px-3 py-3 text-slate-300">
                            {formatPercentage(
                              item.gross_profit_margin_percentage
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {result.product_profitability.length > 20 && (
                  <p className="mt-3 text-xs text-slate-500">
                    Showing the first 20 of{" "}
                    {result.product_profitability.length} products.
                  </p>
                )}
              </Section>
            )}

            {/* Category profitability */}
            {result.category_profitability && (
              <Section
                title="Category Profitability"
                description="Revenue and profit grouped by product category."
              >
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[600px] text-left text-sm">
                    <thead className="text-xs uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-3">Category</th>
                        <th className="px-3 py-3">Revenue</th>
                        <th className="px-3 py-3">Cost</th>
                        <th className="px-3 py-3">Gross Profit</th>
                        <th className="px-3 py-3">Margin</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800">
                      {result.category_profitability.map((item) => (
                        <tr key={item.category}>
                          <td className="px-3 py-3 font-medium text-slate-200">
                            {item.category}
                          </td>
                          <td className="px-3 py-3 text-slate-300">
                            {formatMoney(item.net_revenue, item.currency)}
                          </td>
                          <td className="px-3 py-3 text-slate-300">
                            {formatMoney(item.net_cogs, item.currency)}
                          </td>
                          <td className="px-3 py-3 text-slate-200">
                            {formatMoney(item.gross_profit, item.currency)}
                          </td>
                          <td className="px-3 py-3 text-slate-300">
                            {formatPercentage(
                              item.gross_profit_margin_percentage
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Section>
            )}

            {/* Business insights */}
            {result.insights && (
              <Section
                title="Business Insights"
                description="Rule-based findings generated from calculated business metrics."
              >
                {result.insights.length === 0 ? (
                  <p className="text-sm text-slate-400">
                    No business insights were generated for this dataset.
                  </p>
                ) : (
                  <div className="grid gap-4 lg:grid-cols-2">
                    {result.insights.map((insight, index) => (
                      <div
                        key={`${insight.type}-${index}`}
                        className="rounded-xl border border-slate-800 bg-slate-950/60 p-5"
                      >
                        <p className="text-xs uppercase tracking-wide text-cyan-300">
                          {insight.type.replaceAll("_", " ")}
                        </p>

                        <h3 className="mt-2 font-semibold text-white">
                          {insight.title}
                        </h3>

                        <p className="mt-2 text-sm leading-6 text-slate-400">
                          {insight.message}
                        </p>

                        <p className="mt-3 text-sm font-medium text-slate-200">
                          Value: {formatNumber(insight.value)}
                        </p>

                        {insight.recommendation && (
                          <div className="mt-4 rounded-lg bg-cyan-400/5 p-3">
                            <p className="text-xs font-medium text-cyan-300">
                              Recommendation
                            </p>
                            <p className="mt-1 text-sm text-slate-300">
                              {insight.recommendation}
                            </p>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </Section>
            )}

            <p className="pb-4 text-center text-xs text-slate-600">
              Nexus BI — Analysis results are based on the uploaded dataset.
            </p>
          </div>
        )}
      </div>
    </main>
  );
}

/**
 * Next.js requires a Suspense boundary around useParams() during
 * production prerendering of this dynamic client route.
 */
export default function DatasetAnalysisPage() {
  return (
    <Suspense
      fallback={
        <main className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-300">
          Loading dataset analysis...
        </main>
      }
    >
      <DatasetAnalysisContent />
    </Suspense>
  );
}
