(function initTrendsPage() {
  const dataEl = document.getElementById('trends-data');
  if (!dataEl || typeof Chart === 'undefined') return;

  let trends;
  try {
    trends = JSON.parse(dataEl.textContent);
  } catch (_) {
    return;
  }

  const fillCharts = [];
  const speedCharts = [];
  let yMode = 'pct';
  let dataSource = 'by_volume';

  const SPEED_AVG_COLOR = '#1e5a8a';
  const SPEED_LAST_COLOR = '#c45c26';

  const yConfig = {
    pct: {
      field: 'pct',
      target: 'target_pct',
      label: 'Fill % of plan',
      suggestedMax: 100,
    },
    m3: {
      field: 'm3',
      target: 'target_m3',
      label: 'Bunkered volume (m³)',
      suggestedMax: undefined,
    },
  };

  const sourceLabels = {
    by_volume: 'by volume',
    by_soundings: 'by soundings',
  };

  const formatTimelineMinutes = (value) => {
    const total = Math.round(Number(value));
    const mins = ((total % (24 * 60)) + 24 * 60) % (24 * 60);
    const h = Math.floor(mins / 60);
    const m = mins % 60;
    return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`;
  };

  const currentBlocks = () => trends[dataSource]?.grades || [];
  const currentSpeedBlocks = () => trends[dataSource]?.speeds || [];

  const fillXLimitsByIdx = [];

  const xLimitsForGrade = (idx) => {
    const fillBlock = currentBlocks()[idx];
    if (fillBlock?.tanks?.length) {
      return xRange(fillBlock);
    }
    const speedBlock = currentSpeedBlocks()[idx];
    if (speedBlock?.points?.length) {
      return xRangeFromPoints(speedBlock.points);
    }
    return { min: 0, max: 24 * 60 };
  };

  const xScaleOptions = (block, xLimits) => ({
    type: 'linear',
    min: xLimits.min,
    max: xLimits.max,
    title: {
      display: true,
      text: block.time_label || 'Monitoring time',
    },
    grid: { color: 'rgba(26, 47, 74, 0.08)' },
    ticks: {
      maxRotation: 0,
      callback(value) {
        return formatTimelineMinutes(value);
      },
    },
  });

  const buildDataset = (block, tank, mode) => {
    const cfg = yConfig[mode];
    const target = tank[cfg.target];
    const data = tank.points.map((p) => ({
      x: p.x,
      y: p[cfg.field],
      time: p.time,
      eta: false,
    }));

    if (tank.eta_x != null && target != null) {
      data.push({
        x: tank.eta_x,
        y: target,
        time: tank.eta,
        eta: true,
      });
    }

    data.sort((a, b) => a.x - b.x);

    return {
      label: tank.tank_id,
      data,
      borderColor: tank.color,
      backgroundColor: tank.color,
      pointBackgroundColor: data.map((p) => (p.eta ? '#fff' : tank.color)),
      pointBorderColor: tank.color,
      pointBorderWidth: data.map((p) => (p.eta ? 2 : 1)),
      pointRadius: data.map((p) => (p.eta ? 5 : 4)),
      pointHoverRadius: 6,
      borderWidth: 2,
      tension: 0.1,
      segment: {
        borderDash: (ctx) => {
          const p1 = ctx.chart.data.datasets[ctx.datasetIndex].data[ctx.p1DataIndex];
          return p1?.eta ? [7, 5] : undefined;
        },
      },
    };
  };

  const buildDatasets = (block, mode) =>
    block.tanks.map((tank) => buildDataset(block, tank, mode));

  const buildSpeedDatasets = (block) => [
    {
      label: 'Avg speed (TOTAL)',
      data: block.points.map((p) => ({
        x: p.x,
        y: p.avg_speed_m3h,
        time: p.time,
      })),
      borderColor: SPEED_AVG_COLOR,
      backgroundColor: SPEED_AVG_COLOR,
      pointBackgroundColor: SPEED_AVG_COLOR,
      pointBorderColor: SPEED_AVG_COLOR,
      borderWidth: 2,
      tension: 0.1,
      spanGaps: false,
    },
    {
      label: 'Last speed (TOTAL)',
      data: block.points.map((p) => ({
        x: p.x,
        y: p.last_speed_m3h,
        time: p.time,
      })),
      borderColor: SPEED_LAST_COLOR,
      backgroundColor: SPEED_LAST_COLOR,
      pointBackgroundColor: SPEED_LAST_COLOR,
      pointBorderColor: SPEED_LAST_COLOR,
      borderWidth: 2,
      tension: 0.1,
      spanGaps: false,
    },
  ];

  const xRangeFromPoints = (points, extraX = []) => {
    let min = Infinity;
    let max = -Infinity;
    points.forEach((p) => {
      if (p.x != null) {
        min = Math.min(min, p.x);
        max = Math.max(max, p.x);
      }
    });
    extraX.forEach((x) => {
      min = Math.min(min, x);
      max = Math.max(max, x);
    });
    if (!Number.isFinite(min) || !Number.isFinite(max)) {
      return { min: 0, max: 24 * 60 };
    }
    const pad = Math.max(15, Math.round((max - min) * 0.04));
    return { min: Math.max(0, min - pad), max: max + pad };
  };

  const xRange = (block) => {
    let min = Infinity;
    let max = -Infinity;
    block.tanks.forEach((tank) => {
      tank.points.forEach((p) => {
        min = Math.min(min, p.x);
        max = Math.max(max, p.x);
      });
      if (tank.eta_x != null) {
        min = Math.min(min, tank.eta_x);
        max = Math.max(max, tank.eta_x);
      }
    });
    if (!Number.isFinite(min) || !Number.isFinite(max)) {
      return { min: 0, max: 24 * 60 };
    }
    const pad = Math.max(15, Math.round((max - min) * 0.04));
    return { min: Math.max(0, min - pad), max: max + pad };
  };

  const renderLegend = (block, chartIdx) => {
    const ul = document.getElementById(`trends-legend-${chartIdx}`);
    if (!ul) return;
    if (!block.tanks.length) {
      ul.innerHTML = '';
      ul.hidden = true;
      return;
    }
    ul.hidden = false;
    ul.innerHTML = block.tanks
      .map(
        (t) =>
          `<li><span class="trends-swatch" style="background:${t.color}"></span>${t.tank_id}</li>`,
      )
      .join('');
  };

  const updateEmptyState = (idx, block, kind) => {
    const prefix = kind === 'speed' ? 'trends-speed' : 'trends';
    const wrap = document.getElementById(`${prefix}-wrap-${idx}`) ||
      document.getElementById(`${prefix}-chart-wrap-${idx}`);
    const legendNote = kind === 'fill'
      ? document.getElementById(`trends-legend-note-${idx}`)
      : null;
    const empty = document.getElementById(`${prefix}-empty-${idx}`);
    const hasData = kind === 'speed'
      ? Boolean(block.points?.length)
      : Boolean(block.tanks?.length);
    if (wrap) wrap.hidden = !hasData;
    if (legendNote) legendNote.hidden = !hasData;
    if (empty) {
      empty.hidden = hasData;
      if (!hasData) {
        empty.textContent = kind === 'speed'
          ? `No ${sourceLabels[dataSource]} speed data for this grade yet.`
          : `No ${sourceLabels[dataSource]} readings for this grade yet.`;
      }
    }
  };

  const destroyFillCharts = () => {
    fillCharts.forEach(({ chart }) => chart.destroy());
    fillCharts.length = 0;
  };

  const destroySpeedCharts = () => {
    speedCharts.forEach(({ chart }) => chart.destroy());
    speedCharts.length = 0;
  };

  const renderFillCharts = () => {
    destroyFillCharts();
    fillXLimitsByIdx.length = 0;
    currentBlocks().forEach((block, idx) => {
      const canvas = document.getElementById(`trends-chart-${idx}`);
      updateEmptyState(idx, block, 'fill');
      if (!canvas || !block.tanks.length) {
        fillXLimitsByIdx[idx] = xLimitsForGrade(idx);
        renderLegend(block, idx);
        return;
      }

      const xLimits = xLimitsForGrade(idx);
      fillXLimitsByIdx[idx] = xLimits;

      const chart = new Chart(canvas, {
        type: 'line',
        data: {
          datasets: buildDatasets(block, yMode),
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          parsing: false,
          interaction: { mode: 'nearest', axis: 'x', intersect: false },
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                title(items) {
                  const raw = items[0]?.raw;
                  if (!raw) return '';
                  return raw.eta ? `${raw.time} (ETA)` : raw.time;
                },
                label(ctx) {
                  const val = ctx.parsed.y;
                  if (val == null) return `${ctx.dataset.label}: —`;
                  const raw = ctx.raw;
                  const text =
                    yMode === 'pct'
                      ? `${val.toFixed(1)}%`
                      : `${val.toFixed(2)} m³`;
                  return `${ctx.dataset.label}${raw?.eta ? ' (ETA)' : ''}: ${text}`;
                },
              },
            },
          },
          scales: {
            x: xScaleOptions(block, xLimits),
            y: {
              title: { display: true, text: yConfig[yMode].label },
              beginAtZero: true,
              suggestedMax: yConfig[yMode].suggestedMax,
              grid: { color: 'rgba(26, 47, 74, 0.08)' },
              ticks: {
                callback(value) {
                  if (yMode === 'pct') return `${value}%`;
                  return `${value} m³`;
                },
              },
            },
          },
        },
      });

      fillCharts.push({ chart, block });
      renderLegend(block, idx);
    });
  };

  const renderSpeedCharts = () => {
    destroySpeedCharts();
    currentSpeedBlocks().forEach((block, idx) => {
      const canvas = document.getElementById(`trends-speed-chart-${idx}`);
      updateEmptyState(idx, block, 'speed');
      if (!canvas || !block.points?.length) {
        return;
      }

      const fillBlock = currentBlocks()[idx];
      const xLimits = fillXLimitsByIdx[idx] || xLimitsForGrade(idx);

      const chart = new Chart(canvas, {
        type: 'line',
        data: {
          datasets: buildSpeedDatasets(block),
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          parsing: false,
          interaction: { mode: 'nearest', axis: 'x', intersect: false },
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                title(items) {
                  return items[0]?.raw?.time || '';
                },
                label(ctx) {
                  const val = ctx.parsed.y;
                  if (val == null) return `${ctx.dataset.label}: —`;
                  return `${ctx.dataset.label}: ${val.toFixed(2)} m³/h`;
                },
              },
            },
          },
          scales: {
            x: xScaleOptions(fillBlock || block, xLimits),
            y: {
              title: { display: true, text: 'Speed (m³/h)' },
              beginAtZero: true,
              grid: { color: 'rgba(26, 47, 74, 0.08)' },
              ticks: {
                callback(value) {
                  return `${value} m³/h`;
                },
              },
            },
          },
        },
      });

      speedCharts.push({ chart, block });
    });
  };

  const renderAll = () => {
    renderFillCharts();
    renderSpeedCharts();
  };

  renderAll();

  document.querySelectorAll('.trends-mode-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const mode = btn.dataset.mode;
      if (!mode || mode === yMode) return;
      yMode = mode;
      document.querySelectorAll('.trends-mode-btn').forEach((b) => {
        b.classList.toggle('active', b.dataset.mode === yMode);
      });
      fillCharts.forEach(({ chart, block }) => {
        chart.data.datasets = buildDatasets(block, yMode);
        chart.options.scales.y.title.text = yConfig[yMode].label;
        chart.options.scales.y.suggestedMax = yConfig[yMode].suggestedMax;
        chart.update();
      });
    });
  });

  document.querySelectorAll('.trends-source-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const source = btn.dataset.source;
      if (!source || source === dataSource || !trends[source]) return;
      dataSource = source;
      document.querySelectorAll('.trends-source-btn').forEach((b) => {
        b.classList.toggle('active', b.dataset.source === dataSource);
      });
      renderAll();
    });
  });
})();
