import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Clock, Crosshair, MapPin, Search, SlidersHorizontal } from "lucide-react";
import { CivicMap } from "../components/CivicMap";
import { SlaBadge } from "../components/SlaBadge";
import { StatusBadge } from "../components/StatusBadge";
import { apiRequest } from "../lib/api";
import { ALL_STATUSES, formatDateTime, formatElapsed, STATUS_META } from "../lib/status";
import type {
  CategoryOut,
  ComplaintStatus,
  DepartmentBrief,
  PublicComplaintList,
} from "../types/api";

const PAGE_SIZE = 12;

export function PublicFeedPage() {
  const navigate = useNavigate();

  const [categories, setCategories] = useState<CategoryOut[]>([]);
  const [departments, setDepartments] = useState<DepartmentBrief[]>([]);
  const [result, setResult] = useState<PublicComplaintList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [searchInput, setSearchInput] = useState("");
  const [q, setQ] = useState("");
  const [categorySlug, setCategorySlug] = useState("");
  const [departmentCode, setDepartmentCode] = useState("");
  const [statusFilter, setStatusFilter] = useState<ComplaintStatus | "">("");

  // Optional PostGIS nearby radius filter
  const [showRadiusFilter, setShowRadiusFilter] = useState(false);
  const [radiusPoint, setRadiusPoint] = useState<{ lat: number; lng: number } | null>(null);
  const [radiusMeters, setRadiusMeters] = useState(3000);
  const [offset, setOffset] = useState(0);

  useEffect(() => {
    void Promise.all([
      apiRequest<CategoryOut[]>("/categories", { auth: false }),
      apiRequest<DepartmentBrief[]>("/public/departments", { auth: false }),
    ])
      .then(([cats, depts]) => {
        setCategories(cats);
        setDepartments(depts);
      })
      .catch(() => {
        // Handled cleanly in feed request
      });
  }, []);

  const loadComplaints = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      params.set("limit", String(PAGE_SIZE));
      params.set("offset", String(offset));
      if (q.trim()) params.set("q", q.trim());
      if (categorySlug) params.set("category_slug", categorySlug);
      if (departmentCode) params.set("department_code", departmentCode);
      if (statusFilter) params.set("status", statusFilter);
      if (showRadiusFilter && radiusPoint) {
        params.set("lat", String(radiusPoint.lat));
        params.set("lon", String(radiusPoint.lng));
        params.set("radius_meters", String(radiusMeters));
      }

      const data = await apiRequest<PublicComplaintList>(
        `/public/complaints?${params.toString()}`,
        { auth: false }
      );
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load complaints.");
    } finally {
      setLoading(false);
    }
  }, [q, categorySlug, departmentCode, statusFilter, showRadiusFilter, radiusPoint, radiusMeters, offset]);

  useEffect(() => {
    void loadComplaints();
  }, [loadComplaints]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setOffset(0);
    setQ(searchInput);
  };

  const handleUseGps = () => {
    if (!navigator.geolocation) {
      setError("Geolocation is not supported by your browser.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setRadiusPoint({
          lat: Number(pos.coords.latitude.toFixed(5)),
          lng: Number(pos.coords.longitude.toFixed(5)),
        });
        setShowRadiusFilter(true);
        setOffset(0);
      },
      () => {
        setError("Could not retrieve your GPS location. Click directly on the map instead.");
      }
    );
  };

  const handleClearFilters = () => {
    setSearchInput("");
    setQ("");
    setCategorySlug("");
    setDepartmentCode("");
    setStatusFilter("");
    setShowRadiusFilter(false);
    setRadiusPoint(null);
    setOffset(0);
  };

  const items = result?.items ?? [];
  const total = result?.total ?? 0;

  const mapMarkers = items.map((c) => ({
    id: c.id,
    trackingCode: c.tracking_code,
    title: c.title,
    status: c.status,
    categoryName: c.category.name,
    lat: c.latitude,
    lng: c.longitude,
  }));

  const mapCenter =
    radiusPoint ??
    (items.length > 0
      ? { lat: items[0].latitude, lng: items[0].longitude }
      : { lat: 28.6139, lng: 77.209 });

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <div className="mb-6 flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Public Civic Issue Feed
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Track neighborhood issues transparently. Reporter identities and exact doorstep pins are hidden for privacy.
          </p>
        </div>
        <span className="text-sm font-medium text-slate-500">
          {total} {total === 1 ? "report" : "reports"} found
        </span>
      </div>

      {/* Filters */}
      <section className="mb-6 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <form onSubmit={handleSearchSubmit} className="grid gap-3 md:grid-cols-12">
          <div className="relative md:col-span-4">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search tracking ID, title, or landmark..."
              className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </div>

          <select
            value={categorySlug}
            onChange={(e) => {
              setCategorySlug(e.target.value);
              setOffset(0);
            }}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500 md:col-span-2"
          >
            <option value="">All Categories</option>
            {categories.map((cat) => (
              <option key={cat.id} value={cat.slug}>
                {cat.name}
              </option>
            ))}
          </select>

          <select
            value={departmentCode}
            onChange={(e) => {
              setDepartmentCode(e.target.value);
              setOffset(0);
            }}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500 md:col-span-2"
          >
            <option value="">All Departments</option>
            {departments.map((dept) => (
              <option key={dept.id} value={dept.code}>
                {dept.name}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value as ComplaintStatus | "");
              setOffset(0);
            }}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500 md:col-span-2"
          >
            <option value="">All Statuses</option>
            {ALL_STATUSES.map((st) => (
              <option key={st} value={st}>
                {STATUS_META[st].label}
              </option>
            ))}
          </select>

          <button
            type="submit"
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white transition hover:bg-slate-800 md:col-span-2"
          >
            Search
          </button>
        </form>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setShowRadiusFilter((prev) => !prev);
                setOffset(0);
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                showRadiusFilter
                  ? "border-blue-600 bg-blue-50 text-blue-700"
                  : "border-slate-200 text-slate-600 hover:bg-slate-50"
              }`}
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              Nearby Radius Filter (PostGIS)
            </button>

            <button
              type="button"
              onClick={handleUseGps}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
            >
              <Crosshair className="h-3.5 w-3.5" />
              Use My GPS
            </button>
          </div>

          <button
            type="button"
            onClick={handleClearFilters}
            className="text-xs font-medium text-slate-500 hover:text-slate-800"
          >
            Clear all filters
          </button>
        </div>

        {showRadiusFilter && (
          <div className="mt-3 flex flex-wrap items-center gap-4 rounded-xl bg-blue-50/70 p-3 text-xs text-slate-700">
            <span className="font-medium text-blue-800">
              {radiusPoint
                ? `Searching within ${(radiusMeters / 1000).toFixed(1)} km of (${radiusPoint.lat.toFixed(3)}, ${radiusPoint.lng.toFixed(3)})`
                : "Click anywhere on the map below (or press 'Use My GPS') to pick a search center."}
            </span>
            <label className="flex items-center gap-2">
              <span>Radius:</span>
              <input
                type="range"
                min={500}
                max={15000}
                step={500}
                value={radiusMeters}
                onChange={(e) => {
                  setRadiusMeters(Number(e.target.value));
                  setOffset(0);
                }}
              />
              <span className="font-semibold">{(radiusMeters / 1000).toFixed(1)} km</span>
            </label>
          </div>
        )}
      </section>

      {error && (
        <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* Map */}
      <section className="mb-6">
        <CivicMap
          center={mapCenter}
          zoom={showRadiusFilter && radiusPoint ? 12 : 11}
          markers={mapMarkers}
          selectedPoint={showRadiusFilter ? radiusPoint : null}
          radiusMeters={showRadiusFilter && radiusPoint ? radiusMeters : null}
          onSelectPoint={
            showRadiusFilter
              ? (pt) => {
                  setRadiusPoint(pt);
                  setOffset(0);
                }
              : undefined
          }
          onMarkerClick={(trackingCode) => navigate(`/complaints/${trackingCode}`)}
          heightClass="h-80"
        />
        <p className="mt-1.5 text-xs text-slate-500">
          {showRadiusFilter
            ? "Tip: Click anywhere on the map to move the PostGIS radius search circle."
            : "Map markers show approximate (~110m rounded) complaint locations."}
        </p>
      </section>

      {/* Cards Grid */}
      {loading ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading public reports...</div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center">
          <MapPin className="mx-auto h-8 w-8 text-slate-400" />
          <h2 className="mt-2 text-base font-semibold text-slate-800">No complaints match your filters</h2>
          <p className="mt-1 text-sm text-slate-500">
            Try clearing filters or broadening your search radius.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((item) => (
            <Link
              key={item.id}
              to={`/complaints/${item.tracking_code}`}
              className="group flex flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition hover:border-blue-300 hover:shadow-md"
            >
              {item.thumbnail_url ? (
                <img
                  src={item.thumbnail_url}
                  alt={item.title}
                  className="h-40 w-full object-cover transition group-hover:scale-[1.02]"
                />
              ) : (
                <div className="flex h-28 items-center justify-center bg-slate-100 text-xs font-medium text-slate-400">
                  No photo attached
                </div>
              )}

              <div className="flex flex-1 flex-col p-4">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-slate-500">
                    {item.tracking_code}
                  </span>
                  <StatusBadge status={item.status} />
                </div>

                <h3 className="mt-2 line-clamp-2 text-base font-semibold text-slate-900 group-hover:text-blue-700">
                  {item.title}
                </h3>

                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
                  <span>
                    <span className="font-medium">{item.category.name}</span> ·{" "}
                    <span>{item.department.code}</span>
                  </span>
                  <SlaBadge sla={item.sla} />
                </div>

                {item.address_landmark && (
                  <p className="mt-1.5 inline-flex items-center gap-1 text-xs text-slate-500">
                    <MapPin className="h-3.5 w-3.5 shrink-0" />
                    <span className="truncate">{item.address_landmark}</span>
                  </p>
                )}

                <div className="mt-auto flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-500">
                  <span className="inline-flex items-center gap-1 font-medium text-slate-700">
                    <Clock className="h-3.5 w-3.5" />
                    {formatElapsed(item.elapsed_hours, item.status)}
                  </span>
                  <span>{formatDateTime(item.created_at)}</span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}

      {/* Pagination */}
      {total > PAGE_SIZE && (
        <div className="mt-6 flex items-center justify-center gap-3">
          <button
            type="button"
            disabled={offset === 0}
            onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
            className="rounded-lg border border-slate-300 bg-white px-4 py-1.5 text-sm font-medium text-slate-700 disabled:opacity-40"
          >
            Previous
          </button>
          <span className="text-sm text-slate-600">
            Page {Math.floor(offset / PAGE_SIZE) + 1} of {Math.ceil(total / PAGE_SIZE)}
          </span>
          <button
            type="button"
            disabled={offset + PAGE_SIZE >= total}
            onClick={() => setOffset(offset + PAGE_SIZE)}
            className="rounded-lg border border-slate-300 bg-white px-4 py-1.5 text-sm font-medium text-slate-700 disabled:opacity-40"
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}
