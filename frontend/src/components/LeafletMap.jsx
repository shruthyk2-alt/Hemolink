import React, { useEffect, useRef } from 'react';
import L from 'leaflet';

function makeCircleIcon(bgColor, label) {
  return L.divIcon({
    className: 'll-map-pin',
    html: `<div style="background:${bgColor};color:#fff;border:2px solid #fff;border-radius:999px;padding:2px 7px;font-size:11px;font-weight:800;box-shadow:0 2px 6px rgba(0,0,0,0.3);white-space:nowrap;">${label}</div>`,
    iconSize: [34, 24],
    iconAnchor: [17, 12],
  });
}

export default function LeafletMap({
  centerLat = 13.0285,
  centerLon = 77.5697,
  locationLabel = 'Search Center',
  radiusKm = 5,
  donors = [],
  bloodBanks = [],
  height = 440,
  showCenterPin = true,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layerRef = useRef(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    mapRef.current = L.map(containerRef.current).setView([centerLat, centerLon], 13);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(mapRef.current);
    layerRef.current = L.layerGroup().addTo(mapRef.current);

    return () => {
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const layer = layerRef.current;
    if (!map || !layer) return;

    layer.clearLayers();
    const zoom = radiusKm <= 3 ? 14 : radiusKm <= 5 ? 13 : 12;
    map.setView([centerLat, centerLon], zoom);

    if (showCenterPin) {
      L.circle([centerLat, centerLon], {
        radius: radiusKm * 1000,
        color: '#842536',
        weight: 2,
        fillColor: '#842536',
        fillOpacity: 0.08,
      })
        .bindTooltip(`Search Radius: ${radiusKm} km`)
        .addTo(layer);

      L.marker([centerLat, centerLon], { icon: makeCircleIcon('#842536', 'HOSPITAL') })
        .bindPopup(`<b>Request Location</b><br/>${locationLabel}`)
        .addTo(layer);
    }

    donors.forEach((d) => {
      const lat = Number(d.approx_lat);
      const lon = Number(d.approx_lon);
      const isExact = d.compatibility_type === 'Exact';
      const color = isExact ? '#27845B' : '#D69A32';

      L.circle([lat, lon], {
        radius: 280,
        color,
        weight: 1,
        fillColor: color,
        fillOpacity: 0.16,
      }).addTo(layer);

      L.marker([lat, lon], { icon: makeCircleIcon(color, d.blood_group) })
        .bindPopup(
          `<b>${d.donor_name}</b><br/>Group: <b>${d.blood_group}</b> (${d.compatibility_type})<br/>Area: ${d.area_name}<br/>Approx. Distance: ${d.distance_km} km<br/><i>Exact home address hidden</i>`
        )
        .addTo(layer);
    });

    bloodBanks.forEach((bb) => {
      const lat = Number(bb.lat);
      const lon = Number(bb.lon);
      const color = bb.is_verified ? '#0277BD' : '#616161';
      const statusText = bb.is_verified ? 'Verified Blood Bank' : 'Pending Verification';
      L.marker([lat, lon], { icon: makeCircleIcon(color, 'BB') })
        .bindPopup(
          `<b>${bb.name}</b><br/>Status: ${statusText}<br/>Phone: ${bb.contact_phone}<br/>${bb.address}`
        )
        .addTo(layer);
    });
  }, [centerLat, centerLon, locationLabel, radiusKm, donors, bloodBanks, showCenterPin]);

  return (
    <div
      ref={containerRef}
      style={{
        width: '100%',
        height: `${height}px`,
        borderRadius: '10px',
        border: '1px solid var(--border)',
        overflow: 'hidden',
      }}
    />
  );
}
