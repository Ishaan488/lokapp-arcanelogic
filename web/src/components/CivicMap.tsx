import { useEffect, useRef } from "react";
import L from "leaflet";
import { STATUS_META } from "../lib/status";
import type { ComplaintStatus } from "../types/api";

export interface CivicMapMarker {
  id: string;
  trackingCode: string;
  title: string;
  status: ComplaintStatus;
  categoryName: string;
  lat: number;
  lng: number;
}

interface CivicMapProps {
  center?: { lat: number; lng: number };
  zoom?: number;
  markers?: CivicMapMarker[];
  onMarkerClick?: (trackingCode: string) => void;
  selectedPoint?: { lat: number; lng: number } | null;
  radiusMeters?: number | null;
  onSelectPoint?: (point: { lat: number; lng: number }) => void;
  heightClass?: string;
}

const DEFAULT_CENTER = { lat: 28.6139, lng: 77.209 };

export function CivicMap({
  center = DEFAULT_CENTER,
  zoom = 12,
  markers = [],
  onMarkerClick,
  selectedPoint = null,
  radiusMeters = null,
  onSelectPoint,
  heightClass = "h-80",
}: CivicMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);
  const onSelectPointRef = useRef(onSelectPoint);
  const onMarkerClickRef = useRef(onMarkerClick);

  onSelectPointRef.current = onSelectPoint;
  onMarkerClickRef.current = onMarkerClick;

  // Initialize Leaflet map once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [center.lat, center.lng],
      zoom,
      scrollWheelZoom: true,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    const group = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerGroupRef.current = group;

    map.on("click", (event: L.LeafletMouseEvent) => {
      if (onSelectPointRef.current) {
        onSelectPointRef.current({
          lat: Number(event.latlng.lat.toFixed(6)),
          lng: Number(event.latlng.lng.toFixed(6)),
        });
      }
    });

    const timer = window.setTimeout(() => {
      map.invalidateSize();
    }, 120);

    return () => {
      window.clearTimeout(timer);
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  // Recenter when center or zoom props change intentionally
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.setView([center.lat, center.lng], zoom, { animate: true });
  }, [center.lat, center.lng, zoom]);

  // Render complaint pins, selected pin, and optional radius circle
  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group) return;

    group.clearLayers();

    for (const m of markers) {
      const meta = STATUS_META[m.status];
      const circleMarker = L.circleMarker([m.lat, m.lng], {
        radius: 8,
        fillColor: meta.pinColor,
        color: "#ffffff",
        weight: 2,
        opacity: 1,
        fillOpacity: 0.92,
      });

      const popupEl = document.createElement("div");
      popupEl.style.minWidth = "170px";

      const codeEl = document.createElement("div");
      codeEl.style.fontWeight = "700";
      codeEl.style.fontSize = "12px";
      codeEl.style.color = "#0f172a";
      codeEl.textContent = m.trackingCode;

      const titleEl = document.createElement("div");
      titleEl.style.fontSize = "13px";
      titleEl.style.marginTop = "2px";
      titleEl.style.color = "#334155";
      titleEl.textContent = m.title;

      const metaEl = document.createElement("div");
      metaEl.style.fontSize = "11px";
      metaEl.style.marginTop = "4px";
      metaEl.style.color = "#64748b";
      metaEl.textContent = `${m.categoryName} · ${meta.label}`;

      popupEl.appendChild(codeEl);
      popupEl.appendChild(titleEl);
      popupEl.appendChild(metaEl);

      if (onMarkerClickRef.current) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.textContent = "View Details →";
        btn.style.marginTop = "8px";
        btn.style.fontSize = "12px";
        btn.style.fontWeight = "600";
        btn.style.color = "#2563eb";
        btn.style.cursor = "pointer";
        btn.addEventListener("click", () => {
          onMarkerClickRef.current?.(m.trackingCode);
        });
        popupEl.appendChild(btn);
      }

      circleMarker.bindPopup(popupEl);
      circleMarker.addTo(group);
    }

    if (selectedPoint) {
      L.circleMarker([selectedPoint.lat, selectedPoint.lng], {
        radius: 9,
        fillColor: "#2563eb",
        color: "#ffffff",
        weight: 3,
        opacity: 1,
        fillOpacity: 1,
      })
        .bindPopup(
          `Selected Pin<br/>${selectedPoint.lat.toFixed(5)}, ${selectedPoint.lng.toFixed(5)}`
        )
        .addTo(group);

      if (radiusMeters && radiusMeters > 0) {
        L.circle([selectedPoint.lat, selectedPoint.lng], {
          radius: radiusMeters,
          color: "#2563eb",
          weight: 1.5,
          fillColor: "#3b82f6",
          fillOpacity: 0.12,
        }).addTo(group);
      }
    }
  }, [markers, selectedPoint, radiusMeters]);

  return (
    <div
      className={`overflow-hidden rounded-xl border border-slate-200 bg-slate-100 ${heightClass} ${
        onSelectPoint ? "cursor-crosshair" : ""
      }`}
    >
      <div ref={containerRef} className="h-full w-full" />
    </div>
  );
}
