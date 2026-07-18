function csrfToken() {
  return document.querySelector('meta[name="csrf-token"]')?.content || '';
}

function csrfHeaders(extra = {}) {
  const token = csrfToken();
  const headers = { ...extra };
  if (token) headers['X-CSRFToken'] = token;
  return headers;
}

function ensureCsrfOnForms() {
  const token = csrfToken();
  if (!token) return;
  document.querySelectorAll('form').forEach((form) => {
    if (form.method && form.method.toLowerCase() !== 'post') return;
    let input = form.querySelector('input[name="csrf_token"]');
    if (!input) {
      input = document.createElement('input');
      input.type = 'hidden';
      input.name = 'csrf_token';
      form.prepend(input);
    }
    input.value = token;
  });
}

/** Live fuel volume preview on Bunker Info page */
function initFuelVolumePreview() {
  const form = document.getElementById('bunker-info-form');
  if (!form) return;

  const grades = ['hfo', 'mgo'];

  const debounce = (fn, ms) => {
    let t;
    return (...args) => {
      clearTimeout(t);
      t = setTimeout(() => fn(...args), ms);
    };
  };

  const gradeActive = (mtRaw) => {
    if (mtRaw === '' || mtRaw == null) return false;
    const v = parseFloat(mtRaw);
    return !Number.isNaN(v) && v > 0;
  };

  const clearGradeRow = (grade) => {
    const density = form.querySelector(`[name="${grade}_density"]`);
    const temp = form.querySelector(`[name="${grade}_load_temp"]`);
    const vcfCell = document.getElementById(`${grade}-vcf-cell`);
    const volCell = document.getElementById(`${grade}-vol-cell`);
    if (density) density.value = '';
    if (temp) temp.value = '';
    if (vcfCell) vcfCell.textContent = '';
    if (volCell) volCell.textContent = '';
  };

  const readPayload = () => ({
    hfo_ordered_mt: form.querySelector('[name="hfo_ordered_mt"]')?.value,
    hfo_density: form.querySelector('[name="hfo_density"]')?.value,
    hfo_load_temp: form.querySelector('[name="hfo_load_temp"]')?.value,
    mgo_ordered_mt: form.querySelector('[name="mgo_ordered_mt"]')?.value,
    mgo_density: form.querySelector('[name="mgo_density"]')?.value,
    mgo_load_temp: form.querySelector('[name="mgo_load_temp"]')?.value,
  });

  const setCalcCell = (cell, value, decimals) => {
    if (!cell) return;
    cell.textContent = value == null ? '' : Number(value).toFixed(decimals);
  };

  const updateSidebar = (data) => {
    document.querySelectorAll('.grade-summary-card').forEach((card) => {
      const title = card.querySelector('.card-title')?.textContent?.trim() || '';
      const isHfo = title.includes('VLSFO') || title.includes('HFO');
      const isMgo = title.includes('LSMGO') || title.includes('MGO');
      const gradeOn = isHfo ? data.hfo_active : isMgo ? data.mgo_active : false;
      card.style.display = gradeOn ? '' : 'none';
      if (!gradeOn) return;
      card.querySelectorAll('.stat-item').forEach((item) => {
        const label = item.querySelector('label')?.textContent?.trim();
        const el = item.querySelector('.stat-value');
        if (!el || !label) return;
        if (label === 'Ordered') {
          const mt = isHfo ? data.hfo_ordered_mt : isMgo ? data.mgo_ordered_mt : null;
          if (mt != null) {
            el.innerHTML = `${Number(mt).toFixed(1)} <span class="stat-unit">MT</span>`;
          }
        }
        if (label === 'Vol @ Load') {
          const vol = isHfo ? data.hfo_vol_at_load : isMgo ? data.mgo_vol_at_load : null;
          if (vol != null) {
            el.innerHTML = `${Number(vol).toFixed(1)} <span class="stat-unit">m³</span>`;
          }
        }
      });
    });
  };

  const refresh = debounce(async () => {
    try {
      const res = await fetch('/api/vol-at-load', {
        method: 'POST',
        headers: csrfHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify(readPayload()),
      });
      if (!res.ok) return;
      const data = await res.json();
      setCalcCell(document.getElementById('hfo-vcf-cell'), data.hfo_vcf, 6);
      setCalcCell(document.getElementById('mgo-vcf-cell'), data.mgo_vcf, 6);
      setCalcCell(document.getElementById('hfo-vol-cell'), data.hfo_vol_at_load, 3);
      setCalcCell(document.getElementById('mgo-vol-cell'), data.mgo_vol_at_load, 3);
      updateSidebar(data);
    } catch (_) {
      /* offline / dev */
    }
  }, 300);

  grades.forEach((grade) => {
    const ordered = form.querySelector(`[name="${grade}_ordered_mt"]`);
    if (!ordered) return;
    const onOrderedChange = () => {
      if (!gradeActive(ordered.value)) {
        clearGradeRow(grade);
      }
      refresh();
    };
    ordered.addEventListener('input', onOrderedChange);
    ordered.addEventListener('change', onOrderedChange);
  });

  form.querySelectorAll('.fuel-input').forEach((el) => {
    el.addEventListener('input', refresh);
    el.addEventListener('change', refresh);
  });
}

/** Optional full operation recalc hook */
document.querySelectorAll('[data-recalc]').forEach((el) => {
  el.addEventListener('change', async () => {
    const opId = el.dataset.operationId;
    if (!opId) return;
    const res = await fetch('/api/recalc', {
      method: 'POST',
      headers: csrfHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify({ operation_id: parseInt(opId, 10) }),
    });
    if (res.ok) console.log('Recalculated', await res.json());
  });
});

/** Monitoring: mode empty when grade time empty; inherit mode from row above. */
function initMonitoringMode() {
  const table = document.querySelector('.monitoring-table');
  if (!table) return;

  const rows = [...table.querySelectorAll('tbody tr.mon-reading-row')];
  const hfoLoadTemp = table.dataset.hfoLoadTemp || '';
  const mgoLoadTemp = table.dataset.mgoLoadTemp || '';

  const slotTimeFilled = (tr, select) => {
    const grade = select.closest('[data-grade]')?.dataset.grade || '';
    const hfo = tr.dataset.gradeHfo === '1';
    const mgo = tr.dataset.gradeMgo === '1';
    const vlsfo = tr.querySelector('.mon-time-input[data-fuel="hfo"]');
    const lsmgo = tr.querySelector('.mon-time-input[data-fuel="mgo"]');
    if (grade.includes('HFO')) {
      return hfo && vlsfo && vlsfo.value.trim() !== '';
    }
    if (grade.includes('MGO') || grade.includes('MDO')) {
      return mgo && lsmgo && lsmgo.value.trim() !== '';
    }
    return false;
  };

  const modeFromRowAbove = (rowIndex, slotIndex, soundingOnly) => {
    if (soundingOnly || rowIndex <= 0) return 'Sounding';
    const prevSelects = rows[rowIndex - 1].querySelectorAll('.mon-mode-select');
    const prev = prevSelects[slotIndex];
    const v = prev?.value?.trim();
    return v === 'Ullage' ? 'Ullage' : 'Sounding';
  };

  const tempFromRowAbove = (rowIndex, slotIndex) => {
    if (rowIndex <= 0) return '';
    const prevInputs = rows[rowIndex - 1].querySelectorAll('.mon-temp-input');
    return prevInputs[slotIndex]?.value?.trim() || '';
  };

  const syncRowModes = (tr, rowIndex) => {
    tr.querySelectorAll('.mon-mode-select').forEach((sel, slotIndex) => {
      const soundingOnly = sel.dataset.soundingOnly === '1';
      if (!slotTimeFilled(tr, sel)) {
        sel.value = '';
        return;
      }
      if (soundingOnly) {
        sel.value = 'Sounding';
        return;
      }
      if (!sel.value) {
        sel.value = modeFromRowAbove(rowIndex, slotIndex, soundingOnly);
      }
    });
  };

  const syncRowTemps = (tr, rowIndex) => {
    tr.querySelectorAll('.mon-tank-temp[data-grade]').forEach((cell, slotIndex) => {
      const grade = cell.dataset.grade || '';
      const hfo = tr.dataset.gradeHfo === '1';
      const mgo = tr.dataset.gradeMgo === '1';
      const vlsfo = tr.querySelector('.mon-time-input[data-fuel="hfo"]');
      const lsmgo = tr.querySelector('.mon-time-input[data-fuel="mgo"]');
      let timeOk = false;
      if (grade.includes('HFO')) timeOk = hfo && vlsfo && vlsfo.value.trim() !== '';
      else if (grade.includes('MGO') || grade.includes('MDO')) {
        timeOk = mgo && lsmgo && lsmgo.value.trim() !== '';
      }
      const valId = cell.dataset.valId;
      const saved = cell.dataset.savedTemp || '';

      if (!timeOk) {
        cell.innerHTML = '';
        return;
      }

      let inp = cell.querySelector('.mon-temp-input');
      if (!inp && valId) {
        cell.innerHTML = `<input name="v_${valId}_temp" type="text" inputmode="decimal" value="${saved}" class="input-sm mon-temp-input">`;
        inp = cell.querySelector('.mon-temp-input');
      }
      if (inp && !inp.value.trim()) {
        const above = tempFromRowAbove(rowIndex, slotIndex);
        if (above) {
          inp.value = above;
        } else if (tr.dataset.isStart === '1') {
          const fallback = grade.includes('HFO') ? hfoLoadTemp : grade.includes('MGO') || grade.includes('MDO') ? mgoLoadTemp : '';
          if (fallback) inp.value = fallback;
        }
      }
    });
  };

  window.syncAllMonitoringRows = () => {
    rows.forEach((tr, rowIndex) => {
      syncRowModes(tr, rowIndex);
      syncRowTemps(tr, rowIndex);
      if (typeof window.syncRowDensity === 'function') {
        window.syncRowDensity(tr);
      }
    });
  };

  rows.forEach((tr, rowIndex) => {
    tr.querySelectorAll('.mon-time-input').forEach((inp) => {
      const handler = () => {
        syncRowModes(tr, rowIndex);
        syncRowTemps(tr, rowIndex);
        syncRowDensity(tr);
      };
      inp.addEventListener('input', handler);
      inp.addEventListener('change', handler);
    });
    syncRowModes(tr, rowIndex);
    syncRowTemps(tr, rowIndex);
    syncRowDensity(tr);
  });
}

/** Live Vol Snd / Mass recalc while editing monitoring rows. */
function initMonitoringLiveCalc() {
  const form = document.querySelector('.monitoring-form');
  const table = document.querySelector('.monitoring-table');
  if (!form || !table) return;

  const opId = table.dataset.opId;
  if (!opId) return;

  const debounce = (fn, ms) => {
    let t;
    return (...args) => {
      clearTimeout(t);
      t = setTimeout(() => fn(...args), ms);
    };
  };

  const formatNum = (value, decimals) => (
    value == null || value === '' ? '' : Number(value).toFixed(decimals)
  );

  const applyCalc = (data) => {
    data.readings.forEach((rd) => {
      const tr = table.querySelector(`tr.mon-reading-row[data-reading-id="${rd.reading_id}"]`);
      if (!tr) return;
      Object.entries(rd.tanks).forEach(([slotIdx, tv]) => {
        tr.querySelectorAll(`[data-slot-index="${slotIdx}"][data-calc]`).forEach((cell) => {
          const key = cell.dataset.calc;
          const decimals = key === 'mass_mt' || key === 'mass_by_snd' ? 3 : 3;
          cell.textContent = formatNum(tv[key], decimals);
        });
      });
    });

    const latestRow = table.querySelector('tr.total-row');
    if (latestRow && data.latest) {
      Object.entries(data.latest).forEach(([slotIdx, tv]) => {
        latestRow.querySelectorAll(`[data-slot-index="${slotIdx}"][data-calc]`).forEach((cell) => {
          const key = cell.dataset.calc;
          cell.textContent = formatNum(tv[key], 3);
        });
      });
    }
  };

  let lastCalcErrorAt = 0;
  const refresh = debounce(async () => {
    if (typeof window.syncAllMonitoringRows === 'function') {
      window.syncAllMonitoringRows();
    }
    try {
      ensureCsrfOnForms();
      const res = await fetch(`/operation/${opId}/monitoring/calc`, {
        method: 'POST',
        headers: csrfHeaders(),
        body: new FormData(form),
      });
      if (!res.ok) {
        const now = Date.now();
        if (now - lastCalcErrorAt > 4000) {
          lastCalcErrorAt = now;
          showPageToast('Live calc failed — check values or reload', false);
        }
        return;
      }
      applyCalc(await res.json());
    } catch (_) {
      const now = Date.now();
      if (now - lastCalcErrorAt > 4000) {
        lastCalcErrorAt = now;
        showPageToast('Live calc failed — check connection', false);
      }
    }
  }, 300);

  form.addEventListener('input', refresh);
  form.addEventListener('change', refresh);
}

/** Density: START = editable; row 2+ = Bunker Info; hidden until grade time is set. */
function initMonitoringDensity() {
  const table = document.querySelector('.monitoring-table');
  if (!table) return;

  const hfoDen = table.dataset.hfoDensity;
  const mgoDen = table.dataset.mgoDensity;

  const bunkerDensityForGrade = (grade) => {
    if (grade.includes('HFO')) return hfoDen;
    if (grade.includes('MGO') || grade.includes('MDO')) return mgoDen;
    return '';
  };

  const slotTimeFilled = (tr, grade) => {
    const hfo = tr.dataset.gradeHfo === '1';
    const mgo = tr.dataset.gradeMgo === '1';
    const vlsfo = tr.querySelector('.mon-time-input[data-fuel="hfo"]');
    const lsmgo = tr.querySelector('.mon-time-input[data-fuel="mgo"]');
    if (grade.includes('HFO')) return hfo && vlsfo && vlsfo.value.trim() !== '';
    if (grade.includes('MGO') || grade.includes('MDO')) {
      return mgo && lsmgo && lsmgo.value.trim() !== '';
    }
    return false;
  };

  window.syncRowDensity = (tr) => {
    const isStart = tr.dataset.isStart === '1';
    tr.querySelectorAll('.mon-tank-density[data-grade]').forEach((cell) => {
      const grade = cell.dataset.grade || '';
      const timeOk = slotTimeFilled(tr, grade);
      const existingInput = cell.querySelector('.mon-density-input');
      const valId = cell.dataset.valId || existingInput?.name?.match(/^v_(\d+)_density$/)?.[1];

      if (!timeOk) {
        cell.innerHTML = '';
        return;
      }

      if (isStart) {
        if (!existingInput && valId) {
          const saved = cell.dataset.savedDensity || '';
          cell.innerHTML = `<input name="v_${valId}_density" type="text" inputmode="decimal" value="${saved}" class="input-sm mon-density-input">`;
        }
        return;
      }

      const den = bunkerDensityForGrade(grade);
      cell.innerHTML = den
        ? `<span class="mon-density-display num">${parseFloat(den).toFixed(1)}</span>`
        : '';
    });
  };

  table.querySelectorAll('tbody tr.mon-reading-row').forEach((tr) => {
    tr.querySelectorAll('.mon-tank-density[data-grade]').forEach((cell) => {
      const inp = cell.querySelector('.mon-density-input');
      if (inp) cell.dataset.savedDensity = inp.value;
    });
    syncRowDensity(tr);
  });
}

document.addEventListener('DOMContentLoaded', () => {
  ensureCsrfOnForms();
  initFuelVolumePreview();
  initMonitoringDensity();
  initMonitoringMode();
  initMonitoringLiveCalc();
  initPageAjaxSave();
});

function dismissFlashMessages() {
  document.querySelectorAll('.flash').forEach((el) => {
    window.setTimeout(() => {
      el.style.transition = 'opacity 0.35s ease';
      el.style.opacity = '0';
      window.setTimeout(() => el.remove(), 350);
    }, 2500);
  });
}

function showPageToast(message, ok = true) {
  let toast = document.querySelector('.page-toast') || document.querySelector('.monitoring-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.className = 'page-toast';
    toast.setAttribute('role', 'status');
    toast.setAttribute('aria-live', 'polite');
    document.body.appendChild(toast);
  }
  clearTimeout(showPageToast._hideTimer);
  toast.textContent = message;
  toast.className = `${toast.classList.contains('monitoring-toast') ? 'monitoring-toast' : 'page-toast'} ${ok ? 'ok' : 'error'}`;
  requestAnimationFrame(() => toast.classList.add('is-visible'));
  showPageToast._hideTimer = window.setTimeout(() => {
    toast.classList.remove('is-visible');
  }, 2500);
}

function applyBunkerPlanRows(rows) {
  if (!rows) return;
  rows.forEach((row) => {
    const tr = document.querySelector(`tr[data-plan-sequence="${row.sequence}"]`);
    if (!tr) return;
    tr.classList.remove('plan-row-excluded', 'risk-danger', 'risk-warn', 'risk-safe');
    if (!row.included) {
      tr.classList.add('plan-row-excluded');
    } else {
      const util = row.final_fill_pct || 0;
      if (util > 1) tr.classList.add('risk-danger');
      else if (util > 0.95) tr.classList.add('risk-warn');
      else if (util > 0) tr.classList.add('risk-safe');
    }
    const setCalc = (name, value, decimals) => {
      const cell = tr.querySelector(`[data-plan-calc="${name}"]`);
      if (!cell) return;
      if (value == null || !row.included) {
        cell.textContent = '';
        return;
      }
      cell.textContent = Number(value).toFixed(decimals);
    };
    setCalc('planned_m3', row.planned_m3, 3);
    if (row.final_fill_pct != null && row.included) {
      const cell = tr.querySelector('[data-plan-calc="final_fill_pct"]');
      if (cell) cell.textContent = `${(row.final_fill_pct * 100).toFixed(1)}%`;
    } else {
      const cell = tr.querySelector('[data-plan-calc="final_fill_pct"]');
      if (cell) cell.textContent = '';
    }
    const sndCell = tr.querySelector('[data-plan-calc="expected_snd_cm"]');
    if (sndCell) {
      sndCell.textContent = row.included && row.expected_snd_cm != null
        ? String(Math.round(row.expected_snd_cm)) : '';
    }
    const ullCell = tr.querySelector('[data-plan-calc="expected_ull_cm"]');
    if (ullCell) {
      ullCell.textContent = row.included && row.expected_ull_cm != null
        ? String(Math.round(row.expected_ull_cm)) : '';
    }
  });
}

function initPageAjaxSave() {
  dismissFlashMessages();

  document.querySelectorAll('form.page-ajax-form').forEach((form) => {
    const url = form.dataset.saveUrl;
    const msg = form.dataset.saveMessage || 'Saved';
    const btn = form.querySelector('.page-save-btn');
    if (!url || !btn) return;

    form.addEventListener('submit', (e) => e.preventDefault());

    btn.addEventListener('click', async () => {
      const beforeSave = form.dataset.beforeSave;
      if (beforeSave && typeof window[beforeSave] === 'function') {
        window[beforeSave]();
      }
      btn.disabled = true;
      try {
        ensureCsrfOnForms();
        const res = await fetch(url, {
          method: 'POST',
          headers: csrfHeaders(),
          body: new FormData(form),
        });
        let data = {};
        try {
          data = await res.json();
        } catch (_) {
          data = {};
        }
        if (res.ok) {
          showPageToast(data.message || msg, true);
          if (form.dataset.saveKind === 'plan') {
            applyBunkerPlanRows(data.rows);
          }
        } else {
          showPageToast(data.error || data.message || `Save failed (${res.status})`, false);
        }
      } catch (_) {
        showPageToast('Save failed — check connection', false);
      } finally {
        btn.disabled = false;
      }
    });
  });
}
