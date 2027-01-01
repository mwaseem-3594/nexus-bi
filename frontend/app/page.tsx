
"use client";

import { useEffect, useMemo, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "../lib/auth-context";

import {
  LayoutDashboard,
  Database,
  DollarSign,
  ShoppingCart,
  Wallet,
  TrendingUp,
  Menu,
  X,
  Sparkles,
  FileSpreadsheet,
  AlertCircle,
  BarChart3,
  Package,
  FileText,
  ArrowUpRight,
  RefreshCw,
  CalendarDays,
  Activity,
  LogOut,
} from "lucide-react";

import type { LucideIcon } from "lucide-react";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { apiRequest } from "../lib/api";
import { getCsrfToken, logout } from "../lib/auth";

// --------------------------------------------------
// TYPES
// --------------------------------------------------

type SalesMetrics = {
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
};

type DailyRevenue = {
  date: string;
  net_revenue: number;
};

type MonthlyRevenue = {
  month: string;
  net_revenue: number;
  previous_month_revenue: number | null;
  revenue_change: number | null;
  growth_percentage: number | null;
};

type SalesGrowth = {
  currency: string;
  daily_revenue: DailyRevenue[];
  monthly_revenue: MonthlyRevenue[];
  best_performing_month: {
    month: string;
    net_revenue: number;
  } | null;
};

type ProfitabilityItem = {
  product_id?: string;
  product_name?: string;
  category?: string;
  gross_profit: number;
  gross_profit_margin_percentage: number | null;
  net_revenue: number;
};

type BusinessInsight = {
  type: string;
  title: string;
  message: string;
  value: number;
  evidence?: Record<string, unknown> | null;
  recommendation?: string | null;
};

type AnalysisResult = {
  status: string;
  message: string;
  metrics?: SalesMetrics | null;
  sales_growth?: SalesGrowth | null;
  product_profitability?: ProfitabilityItem[] | null;
  category_profitability?: ProfitabilityItem[] | null;
  insights?: BusinessInsight[] | null;
};

type HistoryItem = {
  analysis_id: string;
  dataset_id: string | null;
  source_filename: string;
  file_size_bytes: number | null;
  status: "success" | "failed";
  error_message: string | null;
  created_at: string;
};

type HistoryListResponse = {
  status: string;
  message: string;
  data: {
    total_analyses: number;
    page: number;
    page_size: number;
    total_pages: number;
    analyses: HistoryItem[];
  };
};

type HistoryDetailResponse = {
  status: string;
  message: string;
  data: {
    analysis: HistoryItem & {
      result: AnalysisResult | null;
    };
  };
};

type AnalysisRecord = {
  history: HistoryItem;
  result: AnalysisResult;
};

type ChartPoint = {
  label: string;
  revenue: number;
};

// --------------------------------------------------
// CONSTANTS
// --------------------------------------------------

const CURRENCY_FALLBACK = "PKR";

const PERIODS = [
  "Last 12 months",
  "Last 30 days",
  "Last 7 days",
] as const;

// --------------------------------------------------
// FORMATTERS
// --------------------------------------------------

function formatCurrency(
  value: number | null | undefined,
  currency = CURRENCY_FALLBACK
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "—";
  }

  try {
    return new Intl.NumberFormat("en-PK", {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(value);
  } catch {
    return `${currency} ${new Intl.NumberFormat("en-PK", {
      maximumFractionDigits: 0,
    }).format(value)}`;
  }
}

function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "—";
  }

  return new Intl.NumberFormat("en-PK", {
    maximumFractionDigits: 0,
  }).format(value);
}

function formatPercentage(
  value: number | null | undefined
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "—";
  }

  return `${value.toFixed(1)}%`;
}

function formatCompactNumber(value: number): string {
  if (!Number.isFinite(value)) {
    return "0";
  }

  return new Intl.NumberFormat("en", {
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(value);
}

function formatDate(value: string): string {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return value || "—";
  }

  return date.toLocaleDateString("en-PK", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function formatChartDate(value: string): string {
  const date = new Date(`${value.slice(0, 10)}T00:00:00`);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleDateString("en-PK", {
    day: "numeric",
    month: "short",
  });
}

function formatMonth(value: string): string {
  const date = new Date(`${value.slice(0, 7)}-01T00:00:00`);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleDateString("en-PK", {
    month: "short",
    year: "2-digit",
  });
}

// --------------------------------------------------
// CHART DATA
// --------------------------------------------------

function getChartData(
  growth: SalesGrowth | null | undefined,
  period: string
): ChartPoint[] {
  if (!growth) {
    return [];
  }

  if (period === "Last 12 months") {
    return (growth.monthly_revenue ?? []).map((item) => ({
      label: formatMonth(item.month),
      revenue: Number(item.net_revenue) || 0,
    }));
  }

  const days = period === "Last 7 days" ? 7 : 30;
  const cutoff = new Date();

  cutoff.setHours(0, 0, 0, 0);
  cutoff.setDate(cutoff.getDate() - (days - 1));

  return (growth.daily_revenue ?? [])
    .filter((item) => {
      const date = new Date(`${item.date.slice(0, 10)}T00:00:00`);

      return (
        !Number.isNaN(date.getTime()) &&
        date >= cutoff
      );
    })
    .map((item) => ({
      label: formatChartDate(item.date),
      revenue: Number(item.net_revenue) || 0,
    }));
}

// --------------------------------------------------
// SHARED STYLES
// --------------------------------------------------

const panelClass =
  "rounded-2xl border border-slate-800/80 bg-[#111E30] shadow-lg shadow-black/10";

// --------------------------------------------------
// SIDEBAR
// --------------------------------------------------

function Sidebar({
  mobileOpen,
  onClose,
  onNavigate,
  onLogout,
  isLoggingOut,
}: {
  mobileOpen: boolean;
  onClose: () => void;
  onNavigate: (path: string) => void;
  onLogout: () => void;
  isLoggingOut: boolean;
}) {
  const pathname = usePathname();

  const navigation: {
    label: string;
    icon: LucideIcon;
    path: string;
  }[] = [
    {
      label: "Dashboard",
      icon: LayoutDashboard,
      path: "/",
    },
    {
      label: "Datasets",
      icon: Database,
      path: "/datasets",
    },
    {
      label: "Reports",
      icon: FileText,
      path: "/reports",
    },
  ];

  return (
    <>
      {mobileOpen && (
        <button
          type="button"
          aria-label="Close navigation overlay"
          onClick={onClose}
          className="fixed inset-0 z-40 bg-black/70 backdrop-blur-sm lg:hidden"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-slate-800 bg-[#0B1422] text-white transition-transform duration-300 lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* BRAND */}

        <div className="flex h-[76px] items-center justify-between border-b border-slate-800 px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-cyan-500 shadow-lg shadow-blue-500/20">
              <BarChart3 size={21} className="text-white" />
            </div>

            <div>
              <h1 className="text-lg font-bold tracking-tight">
                NEXUS <span className="text-cyan-400">BI</span>
              </h1>

              <p className="text-[9px] font-semibold tracking-[2px] text-slate-500">
                BUSINESS INTELLIGENCE
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close sidebar"
            className="rounded-lg p-2 text-slate-400 transition hover:bg-slate-800 hover:text-white lg:hidden"
          >
            <X size={20} />
          </button>
        </div>

        {/* NAVIGATION */}

        <div className="px-4 pt-8">
          <p className="mb-3 px-3 text-[10px] font-semibold uppercase tracking-[1.8px] text-slate-500">
            Workspace
          </p>

          <nav className="space-y-1">
            {navigation.map((item) => {
              const Icon = item.icon;

              const active =
                item.path === "/"
                  ? pathname === "/"
                  : pathname === item.path ||
                    pathname.startsWith(`${item.path}/`);

              return (
                <button
                  type="button"
                  key={item.path}
                  onClick={() => {
                    onNavigate(item.path);
                    onClose();
                  }}
                  aria-current={active ? "page" : undefined}
                  className={`group flex w-full items-center gap-3 rounded-xl border px-3 py-3 text-sm transition-all duration-200 ${
                    active
                      ? "border-blue-400/20 bg-blue-500/15 font-semibold text-blue-300"
                      : "border-transparent text-slate-400 hover:bg-slate-800/70 hover:text-white"
                  }`}
                >
                  <Icon
                    size={18}
                    className={
                      active
                        ? "text-blue-400"
                        : "text-slate-500 transition group-hover:text-slate-200"
                    }
                  />

                  {item.label}

                  {active && (
                    <span className="ml-auto h-1.5 w-1.5 rounded-full bg-cyan-400" />
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {/* SIDEBAR FOOTER */}

        <div className="mt-auto p-4">
          <div className="rounded-xl border border-slate-700/70 bg-gradient-to-br from-slate-800/80 to-slate-900/80 p-4">
            <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-lg bg-blue-500/15 text-cyan-400">
              <Sparkles size={17} />
            </div>

            <p className="text-sm font-semibold text-slate-100">
              Nexus Intelligence
            </p>

            <p className="mt-1 text-xs leading-5 text-slate-400">
              Turn business data into better decisions.
            </p>

            <p className="mt-3 text-[10px] font-semibold uppercase tracking-wider text-cyan-400">
              Decision intelligence
            </p>
          </div>

          <div className="mt-4 flex items-center gap-3 border-t border-slate-800 px-2 pt-4">
            <div className="flex h-9 w-9 items-center justify-center rounded-full border border-blue-400/20 bg-blue-500/15 text-sm font-bold text-blue-300">
              NB
            </div>

            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-slate-200">
                Nexus BI
              </p>

              <p className="text-xs text-slate-500">
                Business workspace
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onLogout}
            disabled={isLoggingOut}
            className="mt-3 flex w-full items-center gap-3 rounded-xl border border-transparent px-3 py-3 text-sm font-medium text-slate-400 transition hover:border-red-500/20 hover:bg-red-500/10 hover:text-red-300 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <LogOut size={17} />
            <span>{isLoggingOut ? "Signing out..." : "Sign out"}</span>
          </button>
        </div>
      </aside>
    </>
  );
}

// --------------------------------------------------
// METRIC CARD
// --------------------------------------------------

function MetricCard({
  title,
  value,
  description,
  icon: Icon,
}: {
  title: string;
  value: string;
  description: string;
  icon: LucideIcon;
}) {
  return (
    <div className="group relative overflow-hidden rounded-2xl border border-slate-800/90 bg-[#111E30] p-5 shadow-lg shadow-black/10 transition-all duration-300 hover:-translate-y-1 hover:border-blue-500/40 hover:shadow-xl hover:shadow-blue-950/20">
      <div className="pointer-events-none absolute -right-8 -top-8 h-28 w-28 rounded-full bg-blue-500/5 blur-2xl transition group-hover:bg-blue-500/10" />

      <div className="relative flex items-center justify-between gap-3">
        <p className="text-sm font-medium text-slate-400">
          {title}
        </p>

        <div className="rounded-xl border border-blue-400/10 bg-blue-500/10 p-2.5 text-blue-400 transition group-hover:bg-blue-500/20">
          <Icon size={19} />
        </div>
      </div>

      <div className="relative mt-6">
        <h3 className="break-words text-2xl font-bold tracking-tight text-white sm:text-[26px]">
          {value}
        </h3>

        <p className="mt-2 text-xs text-slate-500">
          {description}
        </p>
      </div>

      <div className="absolute bottom-0 left-0 h-[2px] w-0 bg-gradient-to-r from-blue-500 to-cyan-400 transition-all duration-300 group-hover:w-full" />
    </div>
  );
}

// --------------------------------------------------
// SMALL METRIC CARD
// --------------------------------------------------

function SmallMetricCard({
  title,
  value,
  icon: Icon,
}: {
  title: string;
  value: string;
  icon: LucideIcon;
}) {
  return (
    <div className={`${panelClass} p-5 transition hover:border-slate-700`}>
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm text-slate-400">
          {title}
        </p>

        <Icon size={18} className="text-slate-500" />
      </div>

      <p className="mt-3 text-2xl font-bold text-white">
        {value}
      </p>
    </div>
  );
}

// --------------------------------------------------
// REVENUE CHART
// --------------------------------------------------

function RevenueChart({
  data,
  currency,
}: {
  data: ChartPoint[];
  currency: string;
}) {
  if (data.length === 0) {
    return (
      <div className="flex h-[290px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-700 px-4 text-center">
        <Activity size={28} className="mb-3 text-slate-600" />

        <p className="text-sm font-medium text-slate-400">
          Revenue trend data is unavailable
        </p>

        <p className="mt-1 text-xs text-slate-600">
          Try another reporting period or select a different analysis.
        </p>
      </div>
    );
  }

  return (
    <div className="h-[290px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart
          data={data}
          margin={{
            top: 15,
            right: 8,
            left: 0,
            bottom: 0,
          }}
        >
          <defs>
            <linearGradient
              id="revenueFill"
              x1="0"
              y1="0"
              x2="0"
              y2="1"
            >
              <stop
                offset="0%"
                stopColor="#38BDF8"
                stopOpacity={0.28}
              />

              <stop
                offset="95%"
                stopColor="#38BDF8"
                stopOpacity={0}
              />
            </linearGradient>
          </defs>

          <CartesianGrid
            stroke="#26364B"
            strokeDasharray="4 4"
            vertical={false}
          />

          <XAxis
            dataKey="label"
            axisLine={false}
            tickLine={false}
            tick={{
              fill: "#94A3B8",
              fontSize: 11,
            }}
            dy={10}
          />

          <YAxis
            axisLine={false}
            tickLine={false}
            tick={{
              fill: "#94A3B8",
              fontSize: 11,
            }}
            tickFormatter={(value) =>
              formatCompactNumber(Number(value))
            }
            width={48}
          />

          <Tooltip
            formatter={(value) => [
              formatCurrency(Number(value), currency),
              "Net revenue",
            ]}
            contentStyle={{
              backgroundColor: "#111E30",
              borderRadius: "12px",
              border: "1px solid #334155",
              color: "#F8FAFC",
              boxShadow: "0 10px 30px rgba(0,0,0,0.3)",
            }}
            labelStyle={{
              color: "#94A3B8",
              marginBottom: "5px",
            }}
            itemStyle={{
              color: "#38BDF8",
            }}
          />

          <Area
            type="monotone"
            dataKey="revenue"
            stroke="#38BDF8"
            strokeWidth={2.5}
            fill="url(#revenueFill)"
            activeDot={{
              r: 5,
              fill: "#38BDF8",
              stroke: "#0B1422",
              strokeWidth: 2,
            }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

// --------------------------------------------------
// PROFITABILITY TABLE
// --------------------------------------------------

function ProfitabilityTable({
  title,
  rows,
  label,
  icon: Icon,
  currency,
}: {
  title: string;
  rows: ProfitabilityItem[];
  label: "product" | "category";
  icon: LucideIcon;
  currency: string;
}) {
  return (
    <section className={`${panelClass} min-w-0 p-5 sm:p-6`}>
      <div className="mb-5 flex items-center gap-2">
        <Icon size={19} className="text-blue-400" />

        <h3 className="font-semibold text-white">
          {title}
        </h3>
      </div>

      {rows.length === 0 ? (
        <p className="py-5 text-sm text-slate-500">
          Profitability data is unavailable for this analysis.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[440px] text-left text-sm">
            <thead className="border-b border-slate-800 text-xs text-slate-500">
              <tr>
                <th className="pb-3 font-medium">
                  {label === "product" ? "Product" : "Category"}
                </th>

                <th className="pb-3 text-right font-medium">
                  Net Revenue
                </th>

                <th className="pb-3 text-right font-medium">
                  Gross Profit
                </th>
              </tr>
            </thead>

            <tbody className="divide-y divide-slate-800/80">
              {rows.map((item, index) => {
                const name =
                  label === "product"
                    ? item.product_name ?? "Unknown product"
                    : item.category ?? "Unknown category";

                return (
                  <tr
                    key={`${label}-${item.product_id ?? name}-${index}`}
                    className="transition hover:bg-slate-800/30"
                  >
                    <td className="max-w-[170px] truncate py-3 font-medium text-slate-300">
                      {name}
                    </td>

                    <td className="whitespace-nowrap py-3 text-right text-slate-400">
                      {formatCurrency(item.net_revenue, currency)}
                    </td>

                    <td className="whitespace-nowrap py-3 text-right font-semibold text-emerald-400">
                      {formatCurrency(item.gross_profit, currency)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

// --------------------------------------------------
// MAIN DASHBOARD
// --------------------------------------------------

export default function Home() {
  const router = useRouter();
  const { accessToken, isLoading } = useAuth();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [isLoggingOut, setIsLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState("");
  const [period, setPeriod] = useState<string>("Last 12 months");

  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [analysisResults, setAnalysisResults] = useState<AnalysisRecord[]>([]);

  const [selectedAnalysisId, setSelectedAnalysisId] = useState("");
  const [loadingDashboard, setLoadingDashboard] = useState(true);
  const [dashboardError, setDashboardError] = useState("");
  const [retryCount, setRetryCount] = useState(0);

  async function handleLogout() {
    setIsLoggingOut(true);
    setLogoutError("");

    try {
      await logout(getCsrfToken());
      router.replace("/login");
    } catch (error) {
      setLogoutError(
        error instanceof Error
          ? error.message
          : "Unable to sign out. Please try again."
      );
    } finally {
      setIsLoggingOut(false);
    }
  }
  // ------------------------------------------------
  // AUTHENTICATION
  // ------------------------------------------------

  useEffect(() => {
    if (!isLoading && !accessToken) {
      router.replace("/login");
    }
  }, [accessToken, isLoading, router]);

  // ------------------------------------------------
  // LOAD DASHBOARD DATA
  // ------------------------------------------------

  useEffect(() => {
    if (isLoading || !accessToken) {
      return;
    }

    const token = accessToken;
    let cancelled = false;

    async function loadDashboard() {
      setLoadingDashboard(true);
      setDashboardError("");

      try {
        const historyResponse =
          await apiRequest<HistoryListResponse>(
            "/api/v1/datasets/analysis-history?page=1&page_size=20",
            {
              accessToken: token,
            }
          );

        if (cancelled) {
          return;
        }

        const historyItems =
          historyResponse.data?.analyses ?? [];

        setHistory(historyItems);

        const successfulAnalyses = historyItems.filter(
          (item) => item.status === "success"
        );

        const details = await Promise.all(
          successfulAnalyses.map(async (item) => {
            try {
              const response =
                await apiRequest<HistoryDetailResponse>(
                  `/api/v1/datasets/analysis-history/${item.analysis_id}`,
                  {
                    accessToken: token,
                  }
                );

              const result =
                response.data?.analysis?.result;

              if (
                !result ||
                result.status !== "success" ||
                !result.metrics
              ) {
                return null;
              }

              return {
                history: item,
                result,
              } satisfies AnalysisRecord;
            } catch {
              return null;
            }
          })
        );

        if (cancelled) {
          return;
        }

        const validResults = details
          .filter(
            (item): item is AnalysisRecord =>
              item !== null
          )
          .sort(
            (a, b) =>
              new Date(b.history.created_at).getTime() -
              new Date(a.history.created_at).getTime()
          );

        setAnalysisResults(validResults);

        setSelectedAnalysisId((current) => {
          const currentExists = validResults.some(
            (item) =>
              item.history.analysis_id === current
          );

          return currentExists
            ? current
            : validResults[0]?.history.analysis_id ?? "";
        });
      } catch (error) {
        if (!cancelled) {
          setDashboardError(
            error instanceof Error
              ? error.message
              : "Could not load dashboard data."
          );
        }
      } finally {
        if (!cancelled) {
          setLoadingDashboard(false);
        }
      }
    }

    void loadDashboard();

    return () => {
      cancelled = true;
    };
  }, [accessToken, isLoading, retryCount]);

  // ------------------------------------------------
  // SELECTED ANALYSIS
  // ------------------------------------------------

  const selectedAnalysis = useMemo(
    () =>
      analysisResults.find(
        (item) =>
          item.history.analysis_id === selectedAnalysisId
      ) ?? null,
    [analysisResults, selectedAnalysisId]
  );

  const result = selectedAnalysis?.result ?? null;
  const metrics = result?.metrics ?? null;
  const growth = result?.sales_growth ?? null;

  const currency = metrics?.currency || CURRENCY_FALLBACK;

  // ------------------------------------------------
  // MONTH-OVER-MONTH REVENUE COMPARISON
  // ------------------------------------------------

  const revenueComparison = useMemo(() => {
    const monthly = [...(growth?.monthly_revenue ?? [])]
      .filter(
        (item) =>
          typeof item.month === "string" &&
          Number.isFinite(item.net_revenue)
      )
      .sort((a, b) => a.month.localeCompare(b.month));

    if (monthly.length === 0) {
      return null;
    }

    const latest = monthly[monthly.length - 1];
    const previous =
      monthly.length > 1 ? monthly[monthly.length - 2] : null;

    return {
      currentMonth: latest.month,
      previousMonth: previous?.month ?? null,
      currentRevenue: latest.net_revenue,
      previousRevenue: latest.previous_month_revenue,
      revenueChange: latest.revenue_change,
      growthPercentage: latest.growth_percentage,
    };
  }, [growth]);

  // ------------------------------------------------
  // CHART DATA
  // ------------------------------------------------

  const chartData = useMemo(
    () => getChartData(growth, period),
    [growth, period]
  );

  // ------------------------------------------------
  // PROFITABILITY DATA
  // ------------------------------------------------

  const topProducts = useMemo(
    () =>
      [...(result?.product_profitability ?? [])]
        .sort(
          (a, b) => b.gross_profit - a.gross_profit
        )
        .slice(0, 5),
    [result]
  );

  const topCategories = useMemo(
    () =>
      [...(result?.category_profitability ?? [])]
        .sort(
          (a, b) => b.gross_profit - a.gross_profit
        )
        .slice(0, 5),
    [result]
  );

  const insights = result?.insights ?? [];

  const successfulCount = history.filter(
    (item) => item.status === "success"
  ).length;

  // ------------------------------------------------
  // AUTH REDIRECT STATE
  // ------------------------------------------------

  if (!isLoading && !accessToken) {
    return null;
  }

  // ------------------------------------------------
  // LOADING SCREEN
  // ------------------------------------------------

  if (isLoading || loadingDashboard) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#080F1C]">
        <div className="text-center">
          <div className="mx-auto h-10 w-10 animate-spin rounded-full border-4 border-slate-700 border-t-blue-500" />

          <p className="mt-4 text-sm font-medium text-slate-400">
            Loading your business dashboard...
          </p>

          <p className="mt-1 text-xs text-slate-600">
            Retrieving your saved analysis data
          </p>
        </div>
      </div>
    );
  }

  // ------------------------------------------------
  // DASHBOARD
  // ------------------------------------------------

  return (
    <div className="flex min-h-screen bg-[#080F1C] text-slate-100">
      <Sidebar
        mobileOpen={mobileOpen}
        onClose={() => setMobileOpen(false)}
        onNavigate={(path) => router.push(path)}
        onLogout={handleLogout}
        isLoggingOut={isLoggingOut}
      />

      <main className="min-w-0 flex-1">
        {logoutError && (
          <div
            role="alert"
            className="mx-4 mt-4 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-300 sm:mx-8"
          >
            {logoutError}
          </div>
        )}

        {/* HEADER */}

        <header className="sticky top-0 z-30 flex h-[76px] items-center justify-between border-b border-slate-800/80 bg-[#0B1422]/95 px-4 backdrop-blur-xl sm:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-lg p-2 text-slate-400 transition hover:bg-slate-800 hover:text-white lg:hidden"
              aria-label="Open navigation"
            >
              <Menu size={21} />
            </button>

            <div className="min-w-0">
              <p className="text-xs text-slate-500">
                Workspace / Overview
              </p>

              <h2 className="truncate text-lg font-semibold text-white">
                Business Dashboard
              </h2>
            </div>
          </div>

          <div className="flex items-center gap-3 sm:gap-5">
            <span className="hidden text-xs text-slate-500 sm:block">
              Saved analysis data
            </span>

            <div className="flex h-9 w-9 items-center justify-center rounded-full border border-blue-400/20 bg-blue-500/15 text-sm font-bold text-blue-300">
              NB
            </div>
          </div>
        </header>

        <div className="mx-auto max-w-[1600px] space-y-8 p-4 sm:p-8 lg:p-10">
          {/* INTRODUCTION */}

          <section className="flex flex-col justify-between gap-5 sm:flex-row sm:items-center">
            <div>
              <p className="text-sm font-medium text-blue-400">
                Business performance overview
              </p>

              <h1 className="mt-2 text-3xl font-bold tracking-tight text-white">
                Dashboard
              </h1>

              <p className="mt-2 max-w-xl text-sm leading-6 text-slate-400">
                Monitor your business performance using your analyzed datasets,
                revenue trends, profitability, and business insights.
              </p>
            </div>

            <button
              type="button"
              onClick={() => router.push("/datasets")}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-blue-500 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-blue-950/30 transition hover:from-blue-500 hover:to-cyan-500"
            >
              <Database size={17} />
              Manage Datasets
              <ArrowUpRight size={16} />
            </button>
          </section>

          {/* ERROR STATE */}

          {dashboardError && (
            <section className="rounded-2xl border border-red-500/20 bg-red-500/5 p-5">
              <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                <div className="flex items-start gap-3">
                  <AlertCircle
                    size={20}
                    className="mt-0.5 shrink-0 text-red-400"
                  />

                  <div>
                    <p className="text-sm font-semibold text-red-300">
                      Could not load dashboard
                    </p>

                    <p className="mt-1 text-sm leading-6 text-red-200/70">
                      {dashboardError}
                    </p>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => setRetryCount((count) => count + 1)}
                  className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg border border-red-400/20 bg-red-500/10 px-4 py-2.5 text-sm font-medium text-red-300 transition hover:bg-red-500/20"
                >
                  <RefreshCw size={15} />
                  Try again
                </button>
              </div>
            </section>
          )}

          {/* EMPTY STATE */}

          {!dashboardError && analysisResults.length === 0 && (
            <section className={`${panelClass} px-6 py-16 text-center sm:py-20`}>
              <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl border border-blue-400/10 bg-blue-500/10 text-blue-400">
                <FileSpreadsheet size={30} />
              </div>

              <h2 className="mt-6 text-xl font-bold text-white">
                Your dashboard is ready
              </h2>

              <p className="mx-auto mt-3 max-w-md text-sm leading-7 text-slate-400">
                Upload a compatible business dataset and run an analysis.
                Your business metrics, revenue trends, profitability, and
                insights will appear here.
              </p>

              <button
                type="button"
                onClick={() => router.push("/datasets")}
                className="mt-7 inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-blue-500"
              >
                <Database size={17} />
                Go to Datasets
              </button>
            </section>
          )}

          {/* ANALYSIS DASHBOARD */}

          {metrics && selectedAnalysis && (
            <>
              {/* ANALYSIS SELECTOR */}

              <section className={`${panelClass} flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-center`}>
                <div className="flex min-w-0 items-start gap-3">
                  <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-blue-500/10 text-blue-400">
                    <FileSpreadsheet size={21} />
                  </div>

                  <div className="min-w-0">
                    <p className="text-[10px] font-semibold uppercase tracking-[1.5px] text-slate-500">
                      Current analysis
                    </p>

                    <p className="mt-1 truncate text-sm font-semibold text-white">
                      {selectedAnalysis.history.source_filename}
                    </p>

                    <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-500">
                      <CalendarDays size={13} />
                      Analyzed{" "}
                      {formatDate(selectedAnalysis.history.created_at)}
                    </p>
                  </div>
                </div>

                {analysisResults.length > 1 && (
                  <select
                    aria-label="Select analysis"
                    value={selectedAnalysisId}
                    onChange={(event) =>
                      setSelectedAnalysisId(event.target.value)
                    }
                    className="w-full rounded-xl border border-slate-700 bg-[#0B1422] px-4 py-3 text-sm text-slate-300 outline-none transition focus:border-blue-500 sm:max-w-[280px]"
                  >
                    {analysisResults.map((item) => (
                      <option
                        key={item.history.analysis_id}
                        value={item.history.analysis_id}
                      >
                        {item.history.source_filename}
                      </option>
                    ))}
                  </select>
                )}
              </section>

              {/* KEY METRICS */}

              <section>
                <div className="mb-5 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-lg font-semibold text-white">
                      Key Business Metrics
                    </h3>

                    <p className="mt-1 text-xs text-slate-500">
                      Financial and operational performance
                    </p>
                  </div>

                  <span className="rounded-full border border-blue-400/10 bg-blue-500/10 px-3 py-1.5 text-[11px] font-medium text-blue-300">
                    Selected analysis
                  </span>
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                  <MetricCard
                    title="Net Revenue"
                    value={formatCurrency(metrics.net_revenue, currency)}
                    description="Revenue after returns"
                    icon={DollarSign}
                  />

                  <MetricCard
                    title="Total Orders"
                    value={formatNumber(metrics.total_orders)}
                    description="Recorded customer orders"
                    icon={ShoppingCart}
                  />

                  <MetricCard
                    title="Gross Profit"
                    value={formatCurrency(metrics.gross_profit, currency)}
                    description={`Margin: ${formatPercentage(metrics.profit_margin_percentage)}`}
                    icon={Wallet}
                  />

                  <MetricCard
                    title="Average Order Value"
                    value={
                      metrics.average_order_value === null
                        ? "—"
                        : formatCurrency(metrics.average_order_value, currency)
                    }
                    description="Average revenue per order"
                    icon={TrendingUp}
                  />
                </div>
              </section>

              {/* MONTH-OVER-MONTH REVENUE COMPARISON */}

              {revenueComparison && (
                <section className={`${panelClass} p-5 sm:p-6`}>
                  <div className="mb-5">
                    <h3 className="text-base font-semibold text-white">
                      Month-over-Month Revenue Comparison
                    </h3>

                    <p className="mt-1 text-xs text-slate-500">
                      Latest available reporting month compared with the previous month
                    </p>
                  </div>

                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                    <MetricCard
                      title={`Current Month (${formatMonth(revenueComparison.currentMonth)})`}
                      value={formatCurrency(
                        revenueComparison.currentRevenue,
                        currency
                      )}
                      description="Latest month's net revenue"
                      icon={DollarSign}
                    />

                    <MetricCard
                      title={
                        revenueComparison.previousMonth
                          ? `Previous Month (${formatMonth(revenueComparison.previousMonth)})`
                          : "Previous Month"
                      }
                      value={formatCurrency(
                        revenueComparison.previousRevenue,
                        currency
                      )}
                      description="Previous month's net revenue"
                      icon={CalendarDays}
                    />

                    <MetricCard
                      title="Revenue Change"
                      value={formatCurrency(
                        revenueComparison.revenueChange,
                        currency
                      )}
                      description={
                        revenueComparison.growthPercentage === null
                          ? "Percentage change unavailable"
                          : `${formatPercentage(
                              revenueComparison.growthPercentage
                            )} compared with previous month`
                      }
                      icon={TrendingUp}
                    />
                  </div>
                </section>
              )}

              {/* REVENUE CHART */}

              <section className={`${panelClass} p-5 sm:p-6`}>
                <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-cyan-500/10 text-cyan-400">
                        <TrendingUp size={18} />
                      </div>

                      <h3 className="font-semibold text-white">
                        Revenue Overview
                      </h3>
                    </div>

                    <p className="mt-2 text-xs text-slate-500">
                      Net revenue over the selected reporting period
                    </p>
                  </div>

                  <select
                    aria-label="Select revenue period"
                    value={period}
                    onChange={(event) => setPeriod(event.target.value)}
                    className="rounded-xl border border-slate-700 bg-[#0B1422] px-4 py-2.5 text-sm text-slate-300 outline-none transition focus:border-blue-500"
                  >
                    {PERIODS.map((item) => (
                      <option key={item} value={item}>
                        {item}
                      </option>
                    ))}
                  </select>
                </div>

                <RevenueChart
                  data={chartData}
                  currency={currency}
                />
              </section>

              {/* OPERATIONAL PERFORMANCE */}

              <section>
                <div className="mb-4">
                  <h3 className="text-base font-semibold text-white">
                    Operational Performance
                  </h3>
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                  <SmallMetricCard
                    title="Return Rate"
                    value={formatPercentage(metrics.return_rate_percentage)}
                    icon={RefreshCw}
                  />

                  <SmallMetricCard
                    title="Discount Rate"
                    value={formatPercentage(metrics.discount_rate_percentage)}
                    icon={DollarSign}
                  />

                  <SmallMetricCard
                    title="Net Quantity Sold"
                    value={formatNumber(metrics.net_quantity_sold)}
                    icon={Package}
                  />
                </div>
              </section>

              {/* BUSINESS INSIGHTS */}

              <section className={`${panelClass} p-5 sm:p-6`}>
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-purple-500/10 text-purple-400">
                      <Sparkles size={19} />
                    </div>

                    <div>
                      <h3 className="font-semibold text-white">
                        Business Insights
                      </h3>

                      <p className="mt-1 text-xs text-slate-500">
                        Insights from the backend analysis engine
                      </p>
                    </div>
                  </div>

                  <span className="rounded-full border border-purple-400/10 bg-purple-500/10 px-3 py-1.5 text-[10px] font-semibold text-purple-300">
                    AI-powered analysis
                  </span>
                </div>

                {insights.length === 0 ? (
                  <p className="mt-7 rounded-xl border border-dashed border-slate-700 p-6 text-center text-sm text-slate-500">
                    No business insights are available for this analysis.
                  </p>
                ) : (
                  <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2">
                    {insights.slice(0, 6).map((insight, index) => (
                      <article
                        key={`${insight.type}-${insight.title}-${index}`}
                        className="rounded-xl border border-slate-800 bg-[#0D1929] p-5 transition hover:border-slate-700"
                      >
                        <div className="flex items-start gap-3">
                          <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-blue-500/10 text-blue-400">
                            <Sparkles size={15} />
                          </div>

                          <div className="min-w-0">
                            <p className="text-sm font-semibold text-slate-200">
                              {insight.title}
                            </p>

                            <p className="mt-2 text-sm leading-6 text-slate-400">
                              {insight.message}
                            </p>
                          </div>
                        </div>

                        {insight.recommendation && (
                          <div className="mt-4 border-t border-slate-800 pt-3">
                            <p className="text-[10px] font-semibold uppercase tracking-wider text-blue-400">
                              Recommendation
                            </p>

                            <p className="mt-1 text-xs leading-6 text-slate-400">
                              {insight.recommendation}
                            </p>
                          </div>
                        )}
                      </article>
                    ))}
                  </div>
                )}
              </section>

              {/* PROFITABILITY */}

              <section>
                <div className="mb-5">
                  <h3 className="text-lg font-semibold text-white">
                    Profitability Analysis
                  </h3>

                  <p className="mt-1 text-xs text-slate-500">
                    Top-performing products and categories by gross profit
                  </p>
                </div>

                <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
                  <ProfitabilityTable
                    title="Product Profitability"
                    rows={topProducts}
                    label="product"
                    icon={Package}
                    currency={currency}
                  />

                  <ProfitabilityTable
                    title="Category Profitability"
                    rows={topCategories}
                    label="category"
                    icon={BarChart3}
                    currency={currency}
                  />
                </div>
              </section>
            </>
          )}

          {/* ANALYSIS HISTORY */}

          <section
            id="recent-analyses"
            className={`${panelClass} overflow-hidden`}
          >
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 p-5 sm:px-6">
              <div>
                <h3 className="font-semibold text-white">
                  Recent Analyses
                </h3>

                <p className="mt-1 text-xs text-slate-500">
                  Your latest dataset analysis activity
                </p>
              </div>

              <span className="rounded-full border border-emerald-400/10 bg-emerald-500/10 px-3 py-1.5 text-xs font-semibold text-emerald-400">
                {successfulCount} successful
              </span>
            </div>

            {history.length === 0 ? (
              <p className="p-6 text-sm text-slate-500">
                No analysis history is available yet.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[680px] text-left text-sm">
                  <thead className="bg-[#0D1929] text-[10px] uppercase tracking-wider text-slate-500">
                    <tr>
                      <th className="px-6 py-4 font-semibold">
                        Dataset
                      </th>

                      <th className="px-6 py-4 font-semibold">
                        Date
                      </th>

                      <th className="px-6 py-4 font-semibold">
                        Status
                      </th>

                      <th className="px-6 py-4 font-semibold">
                        Details
                      </th>
                    </tr>
                  </thead>

                  <tbody className="divide-y divide-slate-800/80">
                    {history.map((item) => (
                      <tr
                        key={item.analysis_id}
                        className="transition hover:bg-slate-800/20"
                      >
                        <td className="max-w-[250px] truncate px-6 py-4 font-medium text-slate-300">
                          {item.source_filename}
                        </td>

                        <td className="whitespace-nowrap px-6 py-4 text-slate-400">
                          {formatDate(item.created_at)}
                        </td>

                        <td className="px-6 py-4">
                          <span
                            className={`inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-[11px] font-semibold ${
                              item.status === "success"
                                ? "bg-emerald-500/10 text-emerald-400"
                                : "bg-red-500/10 text-red-400"
                            }`}
                          >
                            <span
                              className={`h-1.5 w-1.5 rounded-full ${
                                item.status === "success"
                                  ? "bg-emerald-400"
                                  : "bg-red-400"
                              }`}
                            />

                            {item.status}
                          </span>
                        </td>

                        <td className="max-w-[280px] truncate px-6 py-4 text-xs text-slate-500">
                          {item.error_message ?? "Analysis recorded"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* FOOTER */}

          <footer className="flex flex-col justify-between gap-2 border-t border-slate-800/80 py-6 text-xs text-slate-600 sm:flex-row">
            <p>
              © {new Date().getFullYear()} Nexus BI. All rights reserved.
            </p>

            <p>
              Business Intelligence &amp; Decision Intelligence
            </p>
          </footer>
        </div>
      </main>
    </div>
  );
}
