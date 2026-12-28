<template>
  <div class="visit-map">
    <div class="visit-map__header">
      <div>
        <h3>Visits by province / state</h3>
        <p v-if="stats">
          {{ formatNumber(stats.total_views) }} page views ·
          {{ stats.region_count }} regions · {{ stats.country_count }} countries
          <span v-if="stats.unknown_views"> · {{ formatNumber(stats.unknown_views) }} unknown</span>
        </p>
      </div>
      <el-select v-model="days" size="small" style="width: 140px">
        <el-option :value="7" label="Last 7 days" />
        <el-option :value="30" label="Last 30 days" />
        <el-option :value="0" label="All time" />
      </el-select>
    </div>

    <div v-loading="loading" ref="mapEl" class="visit-map__canvas"></div>
    <div v-if="error" class="visit-map__error">{{ error }}</div>

    <div v-if="stats && stats.items.length" class="visit-map__legend">
      <span class="visit-map__legend-label">Bubble size = page views</span>
      <span v-for="item in sizeLegend" :key="item.label">
        <i :style="{ width: item.size + 'px', height: item.size + 'px' }"></i>{{ item.label }}
      </span>
    </div>

    <div v-if="topRegions.length" class="visit-map__top">
      <span v-for="(item, index) in topRegions" :key="`${item.country_code}-${item.region_name}`">
        {{ index + 1 }}. {{ item.label }} ({{ formatNumber(item.views) }})
      </span>
    </div>

    <p class="visit-map__note">
      Bubbles show aggregated page views by province/state, placed at the average
      approximate IP location of that region. IP geolocation is not exact.
      No IP addresses or cookies are stored. GeoIP data by DB-IP (CC BY 4.0);
      boundaries by Natural Earth.
    </p>
  </div>
</template>

<script lang="ts" setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

interface StatItem {
  country_code: string;
  region_name: string;
  views: number;
  latitude: number;
  longitude: number;
}

interface Stats {
  days: number;
  total_views: number;
  country_count: number;
  region_count: number;
  unknown_views: number;
  items: StatItem[];
  updated_at: string;
}

const mapEl = ref<HTMLDivElement | null>(null);
const days = ref(30);
const stats = ref<Stats | null>(null);
const loading = ref(false);
const error = ref('');
const countryNames = ref<Record<string, string>>({});

let map: L.Map | null = null;
let geoLayer: L.GeoJSON | null = null;
let markerLayer: L.LayerGroup | null = null;
let geoData: any = null;

const DOT_COLOR = '#2f80ed';

const formatNumber = (value: number) => value.toLocaleString();

const maxViews = computed(() => {
  const items = stats.value?.items ?? [];
  return items.reduce((max, item) => Math.max(max, item.views), 0);
});

const radiusFor = (views: number) => {
  if (!views || maxViews.value <= 0) return 0;
  return Math.min(20, 4 + 16 * Math.sqrt(views / maxViews.value));
};

const legendValues = computed(() => {
  const max = maxViews.value;
  if (!max) return [];
  if (max >= 1000) return [10, 100, 1000];
  if (max >= 100) return [1, 10, 100];
  if (max >= 10) return [1, 5, 10];
  return [1, max];
});

const sizeLegend = computed(() => legendValues.value.map((value) => ({
  label: formatNumber(value),
  size: Math.max(6, Math.round(radiusFor(value) * 2)),
})));

const topRegions = computed(() => {
  if (!stats.value) return [];
  return stats.value.items.slice(0, 10).map((item) => ({
    ...item,
    label: item.region_name
      || countryNames.value[item.country_code]
      || item.country_code,
  }));
});

const codeOf = (props: any): string => {
  const code = String(props?.ISO_A2_EH || props?.ISO_A2 || '').toUpperCase();
  return code && code !== '-99' ? code : '';
};

const loadGeoJson = async () => {
  if (geoData) return;
  const response = await fetch(`${import.meta.env.BASE_URL}geo/world.geojson`);
  if (!response.ok) {
    throw new Error(`Failed to load map data (${response.status})`);
  }
  geoData = await response.json();

  const names: Record<string, string> = {};
  for (const feature of geoData.features ?? []) {
    const props = feature.properties ?? {};
    const code = codeOf(props);
    if (code && !names[code]) {
      names[code] = props.NAME || props.NAME_EN || props.ADMIN || code;
    }
  }
  countryNames.value = names;
};

const createBaseLayer = () => {
  if (!map || !geoData || geoLayer) return;
  geoLayer = L.geoJSON(geoData, {
    filter: (feature) => codeOf(feature?.properties) !== 'AQ',
    style: {
      fillColor: '#f4f7fb',
      fillOpacity: 0.95,
      color: '#dfe5ec',
      weight: 0.6,
    },
  }).addTo(map);

  try {
    map.fitBounds(geoLayer.getBounds(), { padding: [10, 10] });
  } catch {
    map.setView([20, 0], 2);
  }
};

const renderMarkers = () => {
  if (!map) return;
  if (markerLayer) {
    map.removeLayer(markerLayer);
    markerLayer = null;
  }
  markerLayer = L.layerGroup().addTo(map);

  for (const item of stats.value?.items ?? []) {
    const latitude = Number(item.latitude);
    const longitude = Number(item.longitude);
    if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) continue;
    // 0,0 means the GeoIP database had no coordinates for that visit.
    if (Math.abs(latitude) < 0.01 && Math.abs(longitude) < 0.01) continue;

    const radius = radiusFor(item.views);
    if (!radius) continue;
    const region = item.region_name
      || countryNames.value[item.country_code]
      || item.country_code;

    L.circleMarker([latitude, longitude], {
      radius: radius * 1.9,
      stroke: false,
      fillColor: DOT_COLOR,
      fillOpacity: 0.12,
      interactive: false,
    }).addTo(markerLayer);

    const dot = L.circleMarker([latitude, longitude], {
      radius,
      color: '#ffffff',
      weight: 1.5,
      fillColor: DOT_COLOR,
      fillOpacity: 0.85,
    });
    dot.bindTooltip(
      `${region} (${item.country_code}): ${formatNumber(item.views)} views`,
      { sticky: true },
    );
    dot.on('mouseover', () => dot.bringToFront());
    dot.addTo(markerLayer);
  }
};

const renderMap = () => {
  if (!mapEl.value || !geoData) return;
  if (!map) {
    map = L.map(mapEl.value, {
      zoomControl: true,
      attributionControl: false,
      minZoom: 1,
      maxZoom: 6,
      worldCopyJump: true,
    }).setView([20, 0], 2);
  }
  createBaseLayer();
  renderMarkers();
  setTimeout(() => map?.invalidateSize(), 0);
};

const loadStats = async () => {
  loading.value = true;
  error.value = '';
  try {
    const response = await fetch(`/tips_api/stats/visits/?days=${days.value}`);
    if (!response.ok) {
      throw new Error(`Failed to load statistics (${response.status})`);
    }
    stats.value = await response.json();
    await nextTick();
    renderMap();
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Failed to load statistics';
  } finally {
    loading.value = false;
  }
};

watch(days, () => {
  void loadStats();
});

onMounted(async () => {
  try {
    await loadGeoJson();
    await loadStats();
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Failed to load map';
  }
});

onBeforeUnmount(() => {
  map?.remove();
  map = null;
  geoLayer = null;
  markerLayer = null;
});
</script>

<style scoped>
.visit-map {
  width: 100%;
}

.visit-map__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.visit-map__header h3 {
  margin: 0;
  font-size: 22px;
  font-family: "Helvetica", Times, Sans-serif;
  color: #333;
}

.visit-map__header p {
  margin: 2px 0 0;
  font-size: 13px;
  color: #666;
}

.visit-map__canvas {
  position: relative;
  height: 380px;
  width: 100%;
  border-radius: 6px;
  background: #f8fafc;
}

.visit-map__canvas :deep(.leaflet-container) {
  background: #f8fafc;
  font-family: inherit;
}

.visit-map__legend {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  margin-top: 8px;
  font-size: 12px;
  color: #444;
}

.visit-map__legend-label {
  color: #666;
}

.visit-map__legend i {
  display: inline-block;
  margin-right: 5px;
  vertical-align: middle;
  border-radius: 50%;
  background: #2f80ed;
  opacity: 0.8;
  border: 1px solid #fff;
  box-shadow: 0 0 0 1px rgba(47, 128, 237, 0.25);
}

.visit-map__top {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
  margin-top: 8px;
  font-size: 13px;
  color: #333;
}

.visit-map__note {
  margin-top: 8px;
  font-size: 12px;
  color: #777;
  line-height: 1.4;
}

.visit-map__error {
  margin-top: 6px;
  color: #c0392b;
  font-size: 13px;
}

@media (max-width: 768px) {
  .visit-map__canvas {
    height: 280px;
  }
}
</style>
