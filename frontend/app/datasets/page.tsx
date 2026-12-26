"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
} from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  CheckCircle2,
  Database,
  FileSpreadsheet,
  FileText,
  Loader2,
  RefreshCw,
  Trash2,
  Upload,
  X,
} from "lucide-react";

import { apiRequest } from "../../lib/api";
import { useAuth } from "../../lib/auth-context";

const MAX_FILE_SIZE = 25 * 1024 * 1024;
const DATASETS_PAGE_SIZE = 20;

interface ApiResponse<T> {
  status: string;
  message: string;
  data: T;
}

interface DatasetItem {
  dataset_id: string;
  filename: string;
  file_type: "csv" | "xlsx";
  file_size_bytes: number;
  row_count: number | null;
  column_count: number | null;
  uploaded_at: string | null;
}

interface DatasetListData {
  total_datasets: number;
  page: number;
  page_size: number;
  total_pages: number;
  datasets: DatasetItem[];
}

interface DatasetUploadData {
  dataset_id: string;
  filename: string;
  stored_filename: string;
  file_size_bytes: number;
  row_count: number;
  column_count: number;
  columns: string[];
}

interface DatasetDeleteData {
  dataset_id: string;
  file_deleted: boolean;
  database_record_deleted: boolean;
}

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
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

export default function DatasetsPage() {
  const router = useRouter();
  const { accessToken, isLoading: isAuthLoading } = useAuth();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [datasets, setDatasets] = useState<DatasetItem[]>([]);
  const [totalDatasets, setTotalDatasets] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(0);
  const [isLoadingDatasets, setIsLoadingDatasets] = useState(true);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadDatasets = useCallback(async (
    token: string,
    requestedPage: number = 1
  ) => {
    setIsLoadingDatasets(true);

    try {
      const response = await apiRequest<ApiResponse<DatasetListData>>(
        `/api/v1/datasets?page=${requestedPage}&page_size=${DATASETS_PAGE_SIZE}`,
        { accessToken: token }
      );

      setDatasets(response.data.datasets ?? []);
      setTotalDatasets(response.data.total_datasets ?? 0);
      setPage(response.data.page);
      setTotalPages(response.data.total_pages);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not load datasets."
      );
    } finally {
      setIsLoadingDatasets(false);
    }
  }, []);

  useEffect(() => {
    if (isAuthLoading) return;

    if (!accessToken) {
      router.replace("/login");
      return;
    }

    // Start the request after the effect has finished running.
    // This avoids synchronously updating React state inside the effect.
    const timeoutId = window.setTimeout(() => {
      void loadDatasets(accessToken, page);
    }, 0);

    return () => {
      window.clearTimeout(timeoutId);
    };
  }, [accessToken, isAuthLoading, loadDatasets, page, router]);

  function validateFile(file: File): boolean {
    const extension = file.name.split(".").pop()?.toLowerCase();

    if (extension !== "csv" && extension !== "xlsx") {
      setError("Please select a CSV or Excel (.xlsx) file.");
      setSelectedFile(null);
      return false;
    }

    if (file.size === 0) {
      setError("This file is empty. Please select a file with data.");
      setSelectedFile(null);
      return false;
    }

    if (file.size > MAX_FILE_SIZE) {
      setError("File size must be 25 MB or less.");
      setSelectedFile(null);
      return false;
    }

    setError(null);
    setNotice(null);
    setSelectedFile(file);
    return true;
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (file) validateFile(file);

    // Reset the input so the same file can be selected again.
    event.target.value = "";
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(false);

    const file = event.dataTransfer.files?.[0];
    if (file) validateFile(file);
  }

  async function handleUpload() {
    if (!selectedFile || !accessToken || isUploading) return;

    setIsUploading(true);
    setError(null);
    setNotice(null);

    try {
      const formData = new FormData();
      formData.append("file", selectedFile);

      const response = await apiRequest<ApiResponse<DatasetUploadData>>(
        "/api/v1/datasets/upload",
        {
          method: "POST",
          body: formData,
          accessToken,
        }
      );

      setNotice(
        `Uploaded ${response.data.filename} successfully. ` +
          `${response.data.row_count.toLocaleString()} rows and ` +
          `${response.data.column_count} columns detected.`
      );
      setSelectedFile(null);
      if (page === 1) {
        await loadDatasets(accessToken, 1);
      } else {
        setPage(1);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "File upload failed.");
    } finally {
      setIsUploading(false);
    }
  }

  async function handleDelete(dataset: DatasetItem) {
    if (!accessToken || deletingId !== null) return;

    const confirmed = window.confirm(
      `Delete "${dataset.filename}"? This action cannot be undone.`
    );
    if (!confirmed) return;

    setDeletingId(dataset.dataset_id);
    setError(null);
    setNotice(null);

    try {
      await apiRequest<ApiResponse<DatasetDeleteData>>(
        `/api/v1/datasets/${encodeURIComponent(dataset.dataset_id)}`,
        {
          method: "DELETE",
          accessToken,
        }
      );

      setNotice(`${dataset.filename} was deleted.`);
      const targetPage = datasets.length === 1 && page > 1
        ? page - 1
        : page;
      if (targetPage === page) {
        await loadDatasets(accessToken, targetPage);
      } else {
        setPage(targetPage);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete dataset.");
    } finally {
      setDeletingId(null);
    }
  }

  function handleRefresh() {
    if (!accessToken) return;
    setError(null);
    void loadDatasets(accessToken, page);
  }

  if (isAuthLoading || !accessToken) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-300">
        <Loader2 className="mr-3 h-5 w-5 animate-spin" />
        Checking your session...
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-slate-950 px-4 py-8 text-slate-100 sm:px-6 lg:px-10">
      <div className="mx-auto max-w-7xl">
        <header className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <Link
              href="/"
              className="mb-3 inline-flex items-center gap-2 text-sm text-slate-400 hover:text-white"
            >
              <Database className="h-4 w-4" />
              Nexus BI Dashboard
            </Link>

            <h1 className="text-3xl font-semibold tracking-tight">Datasets</h1>
            <p className="mt-2 text-sm text-slate-400">
              Upload, view, analyse, and manage your business data.
            </p>
          </div>

          <button
            type="button"
            onClick={handleRefresh}
            disabled={isLoadingDatasets}
            className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm font-medium text-slate-200 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <RefreshCw
              className={`h-4 w-4 ${isLoadingDatasets ? "animate-spin" : ""}`}
            />
            Refresh
          </button>
        </header>

        {error && (
          <div
            role="alert"
            className="mb-5 flex items-start gap-3 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-200"
          >
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
            <span className="flex-1">{error}</span>
            <button
              type="button"
              onClick={() => setError(null)}
              aria-label="Dismiss error"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        {notice && (
          <div
            role="status"
            className="mb-5 flex items-start gap-3 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4 text-sm text-emerald-200"
          >
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" />
            <span className="flex-1">{notice}</span>
            <button
              type="button"
              onClick={() => setNotice(null)}
              aria-label="Dismiss message"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        <section className="mb-8 rounded-2xl border border-slate-800 bg-slate-900/70 p-5 sm:p-7">
          <div className="mb-5">
            <h2 className="text-lg font-semibold">Upload a dataset</h2>
            <p className="mt-1 text-sm text-slate-400">
              Add a CSV or Excel file to start analysing your business data.
            </p>
          </div>

          <div
            onDragOver={(event) => {
              event.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            className={`rounded-xl border-2 border-dashed px-5 py-10 text-center transition ${
              isDragging
                ? "border-cyan-400 bg-cyan-400/10"
                : "border-slate-700 bg-slate-950/60 hover:border-slate-500"
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,.xlsx"
              onChange={handleFileChange}
              className="hidden"
            />

            <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-cyan-400/10 text-cyan-300">
              <Upload className="h-6 w-6" />
            </div>

            <p className="font-medium text-slate-100">
              Drag and drop your file here
            </p>
            <p className="mt-1 text-sm text-slate-400">
              or choose a file from your computer
            </p>

            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="mt-5 rounded-lg border border-slate-600 px-4 py-2 text-sm font-medium text-slate-200 hover:border-cyan-400 hover:text-cyan-300"
            >
              Browse files
            </button>

            <p className="mt-4 text-xs text-slate-500">
              CSV or XLSX · Maximum file size 25 MB
            </p>
          </div>

          {selectedFile && (
            <div className="mt-4 flex flex-col gap-3 rounded-xl border border-slate-700 bg-slate-950/70 p-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex min-w-0 items-center gap-3">
                {selectedFile.name.toLowerCase().endsWith(".csv") ? (
                  <FileText className="h-8 w-8 shrink-0 text-emerald-300" />
                ) : (
                  <FileSpreadsheet className="h-8 w-8 shrink-0 text-cyan-300" />
                )}

                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-slate-100">
                    {selectedFile.name}
                  </p>
                  <p className="text-xs text-slate-400">
                    {formatBytes(selectedFile.size)}
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setSelectedFile(null)}
                  disabled={isUploading}
                  className="rounded-lg px-3 py-2 text-sm text-slate-400 hover:bg-slate-800 hover:text-white disabled:opacity-50"
                >
                  Remove
                </button>

                <button
                  type="button"
                  onClick={handleUpload}
                  disabled={isUploading}
                  className="inline-flex items-center justify-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {isUploading ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Upload className="h-4 w-4" />
                  )}
                  {isUploading ? "Uploading..." : "Upload dataset"}
                </button>
              </div>
            </div>
          )}
        </section>

        <section className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/70">
          <div className="flex flex-col gap-2 border-b border-slate-800 px-5 py-5 sm:flex-row sm:items-center sm:justify-between sm:px-7">
            <div>
              <h2 className="text-lg font-semibold">Your datasets</h2>
              <p className="mt-1 text-sm text-slate-400">
                Files uploaded to your organisation.
              </p>
            </div>

            <div className="rounded-lg bg-slate-800 px-3 py-1.5 text-sm text-slate-300">
              {totalDatasets} {totalDatasets === 1 ? "dataset" : "datasets"}
            </div>
          </div>

          {isLoadingDatasets ? (
            <div className="flex items-center justify-center gap-3 px-6 py-16 text-sm text-slate-400">
              <Loader2 className="h-5 w-5 animate-spin" />
              Loading datasets...
            </div>
          ) : datasets.length === 0 ? (
            <div className="px-6 py-16 text-center">
              <Database className="mx-auto h-10 w-10 text-slate-600" />
              <h3 className="mt-4 font-medium text-slate-200">
                No datasets yet
              </h3>
              <p className="mt-1 text-sm text-slate-400">
                Upload your first CSV or Excel file to get started.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[850px] text-left text-sm">
                <thead className="bg-slate-950/60 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-6 py-4 font-medium">File name</th>
                    <th className="px-6 py-4 font-medium">Rows</th>
                    <th className="px-6 py-4 font-medium">Columns</th>
                    <th className="px-6 py-4 font-medium">File size</th>
                    <th className="px-6 py-4 font-medium">Uploaded</th>
                    <th className="px-6 py-4 text-right font-medium">
                      Actions
                    </th>
                  </tr>
                </thead>

                <tbody className="divide-y divide-slate-800">
                  {datasets.map((dataset) => (
                    <tr
                      key={dataset.dataset_id}
                      className="transition hover:bg-slate-800/40"
                    >
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-3">
                          {dataset.file_type === "csv" ? (
                            <FileText className="h-5 w-5 shrink-0 text-emerald-300" />
                          ) : (
                            <FileSpreadsheet className="h-5 w-5 shrink-0 text-cyan-300" />
                          )}
                          <span
                            className="max-w-xs truncate font-medium text-slate-200"
                            title={dataset.filename}
                          >
                            {dataset.filename}
                          </span>
                        </div>
                      </td>

                      <td className="px-6 py-4 tabular-nums text-slate-300">
                        {dataset.row_count?.toLocaleString() ?? "—"}
                      </td>
                      <td className="px-6 py-4 tabular-nums text-slate-300">
                        {dataset.column_count ?? "—"}
                      </td>
                      <td className="px-6 py-4 text-slate-300">
                        {formatBytes(dataset.file_size_bytes)}
                      </td>
                      <td className="px-6 py-4 text-slate-400">
                        {formatDate(dataset.uploaded_at)}
                      </td>

                      <td className="px-6 py-4">
                        <div className="flex items-center justify-end gap-2">
                          <Link
                            href={`/datasets/${encodeURIComponent(dataset.dataset_id)}`}
                            className="inline-flex items-center rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-3 py-2 text-xs font-medium text-cyan-300 hover:bg-cyan-500/20"
                          >
                            Analyse
                          </Link>

                          <button
                            type="button"
                            onClick={() => void handleDelete(dataset)}
                            disabled={deletingId !== null}
                            aria-label={`Delete ${dataset.filename}`}
                            title="Delete dataset"
                            className="inline-flex items-center justify-center rounded-lg p-2 text-slate-400 hover:bg-red-500/10 hover:text-red-300 disabled:cursor-not-allowed disabled:opacity-50"
                          >
                            {deletingId === dataset.dataset_id ? (
                              <Loader2 className="h-4 w-4 animate-spin" />
                            ) : (
                              <Trash2 className="h-4 w-4" />
                            )}
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="flex flex-col gap-3 border-t border-slate-800 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-7">
            <p className="text-xs text-slate-400">
              {totalDatasets === 0 ? (
                "No datasets to display"
              ) : (
                `Showing ${(page - 1) * DATASETS_PAGE_SIZE + 1}-${Math.min(
                  page * DATASETS_PAGE_SIZE,
                  totalDatasets
                )} of ${totalDatasets} datasets`
              )}
            </p>

            {totalPages > 1 && (
              <div className="flex items-center justify-between gap-3 sm:justify-end">
                <button
                  type="button"
                  onClick={() => setPage((current) => Math.max(1, current - 1))}
                  disabled={page <= 1 || isLoadingDatasets}
                  className="rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-300 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  Previous
                </button>

                <span className="whitespace-nowrap text-sm tabular-nums text-slate-400">
                  Page {page} of {totalPages}
                </span>

                <button
                  type="button"
                  onClick={() => setPage((current) => Math.min(totalPages, current + 1))}
                  disabled={page >= totalPages || isLoadingDatasets}
                  className="rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-300 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            )}

            <p className="text-xs text-slate-500">
              Upload and delete permissions are checked by the backend.
            </p>
          </div>
        </section>
      </div>
    </main>
  );
}
