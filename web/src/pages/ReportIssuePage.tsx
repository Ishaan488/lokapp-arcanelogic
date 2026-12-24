import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Crosshair, ImagePlus, Send } from "lucide-react";
import { CivicMap } from "../components/CivicMap";
import { apiRequest } from "../lib/api";
import type { CategoryOut, CitizenComplaintDetail } from "../types/api";

export function ReportIssuePage() {
  const navigate = useNavigate();

  const [categories, setCategories] = useState<CategoryOut[]>([]);
  const [categoryId, setCategoryId] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [landmark, setLandmark] = useState("");
  const [lat, setLat] = useState(28.6139);
  const [lng, setLng] = useState(77.209);
  const [photo, setPhoto] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<CategoryOut[]>("/categories", { auth: false })
      .then((cats) => {
        setCategories(cats);
        if (cats.length > 0) setCategoryId(cats[0].id);
      })
      .catch(() => setError("Could not load issue categories."));
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const selectedCategory = categories.find((c) => c.id === categoryId) ?? null;

  const handlePhotoChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] ?? null;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPhoto(file);
    setPreviewUrl(file ? URL.createObjectURL(file) : null);
  };

  const handleUseGps = () => {
    if (!navigator.geolocation) {
      setError("Geolocation is not supported by your browser.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLat(Number(pos.coords.latitude.toFixed(6)));
        setLng(Number(pos.coords.longitude.toFixed(6)));
        setError(null);
      },
      () => {
        setError("Could not get your GPS position. Click directly on the map to drop a pin.");
      }
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const formData = new FormData();
      formData.append("title", title);
      formData.append("description", description);
      formData.append("category_id", categoryId);
      formData.append("latitude", String(lat));
      formData.append("longitude", String(lng));
      if (landmark.trim()) formData.append("address_landmark", landmark.trim());
      if (photo) formData.append("photo", photo);

      const created = await apiRequest<CitizenComplaintDetail>("/complaints", {
        method: "POST",
        body: formData,
      });
      navigate(`/my/complaints/${created.tracking_code}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit complaint.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-6 sm:px-6">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-slate-900">Report a Civic Issue</h1>
        <p className="mt-1 text-sm text-slate-600">
          Pin the exact location, add a photo if available, and your report will be routed automatically to the right municipal department.
        </p>
      </div>

      {error && (
        <div className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="space-y-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="mb-1 block text-sm font-medium text-slate-700">
              Issue Category
            </label>
            <select
              required
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
            >
              {categories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name}
                </option>
              ))}
            </select>
            {selectedCategory && (
              <p className="mt-1 text-xs text-blue-700">
                Auto-routed to: <strong>{selectedCategory.default_department.name}</strong>
              </p>
            )}
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-slate-700">
              Landmark / Street Hint <span className="text-xs font-normal text-slate-400">(optional)</span>
            </label>
            <input
              type="text"
              maxLength={300}
              value={landmark}
              onChange={(e) => setLandmark(e.target.value)}
              placeholder="e.g. Near Gate 2, Sector 4 Market"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
            />
          </div>
        </div>

        <div>
          <label className="mb-1 block text-sm font-medium text-slate-700">
            Short Title <span className="text-xs font-normal text-slate-400">(min 5 characters)</span>
          </label>
          <input
            type="text"
            required
            minLength={5}
            maxLength={200}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Deep pothole blocking left lane"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
          />
        </div>

        <div>
          <label className="mb-1 block text-sm font-medium text-slate-700">
            Detailed Description <span className="text-xs font-normal text-slate-400">(min 10 characters)</span>
          </label>
          <textarea
            required
            minLength={10}
            maxLength={5000}
            rows={4}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Describe the problem, severity, and how long it has been there..."
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
          />
        </div>

        {/* Location Picker */}
        <div>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <label className="text-sm font-medium text-slate-700">
              Location Pin (click on map or use GPS)
            </label>
            <button
              type="button"
              onClick={handleUseGps}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Crosshair className="h-3.5 w-3.5" />
              Use Device GPS
            </button>
          </div>

          <CivicMap
            center={{ lat, lng }}
            zoom={14}
            selectedPoint={{ lat, lng }}
            onSelectPoint={(pt) => {
              setLat(pt.lat);
              setLng(pt.lng);
            }}
            heightClass="h-72"
          />

          <div className="mt-3 grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-slate-500">Latitude</label>
              <input
                type="number"
                step="any"
                required
                min={-90}
                max={90}
                value={lat}
                onChange={(e) => setLat(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-500">Longitude</label>
              <input
                type="number"
                step="any"
                required
                min={-180}
                max={180}
                value={lng}
                onChange={(e) => setLng(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
          </div>
        </div>

        {/* Photo Upload */}
        <div>
          <label className="mb-1.5 block text-sm font-medium text-slate-700">
            Supporting Photo <span className="text-xs font-normal text-slate-400">(optional · JPEG, PNG, WEBP up to 8 MB)</span>
          </label>
          <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 p-5 text-center transition hover:border-blue-400 hover:bg-blue-50/40">
            <ImagePlus className="h-6 w-6 text-slate-400" />
            <span className="mt-1.5 text-sm font-medium text-slate-700">
              {photo ? photo.name : "Click to attach a photograph of the issue"}
            </span>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={handlePhotoChange}
              className="hidden"
            />
          </label>
          {previewUrl && (
            <img
              src={previewUrl}
              alt="Preview"
              className="mt-3 max-h-56 rounded-xl border border-slate-200 object-cover"
            />
          )}
        </div>

        <button
          type="submit"
          disabled={submitting || !categoryId}
          className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700 disabled:opacity-50"
        >
          <Send className="h-4 w-4" />
          {submitting ? "Submitting report..." : "Submit Civic Issue Report"}
        </button>
      </form>
    </div>
  );
}
