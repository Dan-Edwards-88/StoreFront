/* stores/static/stores/js/admin.js */
(() => {
  "use strict";

  // =============================
  // Utility Functions
  // =============================
  const $ = (sel, ctx = document) => ctx.querySelector(sel);
  const $$ = (sel, ctx = document) => Array.from(ctx.querySelectorAll(sel));
  const on = (el, ev, fn, opts) => el && el.addEventListener(ev, fn, opts);
  const ready = (fn) => {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", fn, { once: true });
    } else {
      fn();
    }
  };
  const debounce = (fn, ms = 80) => {
    let t;
    return (...args) => {
      clearTimeout(t);
      t = setTimeout(() => fn.apply(null, args), ms);
    };
  };

  // =============================
  // Tabs: sync with ?tab=... in URL
  // =============================
  const initTabs = () => {
    const getParamTab = () => {
      const u = new URL(window.location.href);
      return u.searchParams.get("tab") || "general";
    };

    const showTab = (name) => {
      const btn = document.querySelector(`[data-bs-target="#pane-${name}"]`);
      if (!btn) return;

      if (typeof bootstrap !== "undefined" && bootstrap.Tab) {
        bootstrap.Tab.getOrCreateInstance(btn).show();
      } else {
        // Fallback: manual toggle
        document.querySelectorAll(".tab-pane").forEach(p => p.classList.remove("show", "active"));
        document.getElementById(`pane-${name}`)?.classList.add("show", "active");

        document.querySelectorAll(".settings-tabs .nav-link").forEach(a => a.classList.remove("active"));
        btn.classList.add("active");
      }
    };

    // 1) On load: show tab from ?tab=
    showTab(getParamTab());

    // 2) When a tab is shown, write ?tab=... back to URL
    const tabButtons = document.querySelectorAll('[data-bs-toggle="tab"]');

    // Bootstrap path
    tabButtons.forEach(btn => {
      btn.addEventListener("shown.bs.tab", (e) => {
        const targetId = e.target.getAttribute("data-bs-target"); // "#pane-orders"
        if (!targetId) return;
        const clean = targetId.replace("#pane-", "");
        const url = new URL(window.location);
        url.searchParams.set("tab", clean);
        history.replaceState(null, "", url);
      });
    });

    // Fallback (no Bootstrap JS): update URL on click + manual toggle
    if (typeof bootstrap === "undefined" || !bootstrap.Tab) {
      tabButtons.forEach(btn => {
        btn.addEventListener("click", () => {
          const target = btn.getAttribute("data-bs-target");
          if (!target) return;
          const clean = target.replace("#pane-", "");
          showTab(clean);
          const url = new URL(window.location);
          url.searchParams.set("tab", clean);
          history.replaceState(null, "", url);
        });
      });
    }
  };

  // =============================
  // Theme presets
  // =============================
  const initThemePresets = () => {
    const presetSel = $("#preset");
    if (!presetSel) return;

    const PRESETS = {
      minimal: {
        color_bg: "#ffffff", color_surface: "#f8f9fb", color_text: "#111827", color_muted: "#6b7280",
        color_primary: "#2563eb", color_secondary: "#1e40af", nav_bg: "#ffffff", nav_text: "#111827",
        radius: "lg", shadow: "md"
      },
      bold: {
        color_bg: "#0b1020", color_surface: "#11162a", color_text: "#e5e7eb", color_muted: "#9ca3af",
        color_primary: "#e11d48", color_secondary: "#be123c", nav_bg: "#0b1020", nav_text: "#ffffff",
        radius: "md", shadow: "lg"
      },
      pastel: {
        color_bg: "#fffafc", color_surface: "#fff1f7", color_text: "#374151", color_muted: "#6b7280",
        color_primary: "#f472b6", color_secondary: "#fb7185", nav_bg: "#fffafc", nav_text: "#374151",
        radius: "xl", shadow: "sm"
      },
      earth: {
        color_bg: "#fdfaf5", color_surface: "#f3eadf", color_text: "#3f2f25", color_muted: "#7a695d",
        color_primary: "#b7791f", color_secondary: "#92400e", nav_bg: "#f3eadf", nav_text: "#3f2f25",
        radius: "md", shadow: "sm"
      },
      ocean: {
        color_bg: "#f4fbfd", color_surface: "#e0f4f9", color_text: "#063547", color_muted: "#4b7080",
        color_primary: "#0891b2", color_secondary: "#0369a1", nav_bg: "#e0f4f9", nav_text: "#063547",
        radius: "lg", shadow: "md"
      },
      forest: {
        color_bg: "#f6f9f6", color_surface: "#e3efe5", color_text: "#1d3322", color_muted: "#4a6653",
        color_primary: "#15803d", color_secondary: "#166534", nav_bg: "#e3efe5", nav_text: "#1d3322",
        radius: "lg", shadow: "sm"
      },
      sunset: {
        color_bg: "#fff8f3", color_surface: "#ffe9dc", color_text: "#442a1c", color_muted: "#7a5543",
        color_primary: "#f97316", color_secondary: "#ea580c", nav_bg: "#ffe9dc", nav_text: "#442a1c",
        radius: "xl", shadow: "md"
      },
      neon: {
        color_bg: "#0f0f17", color_surface: "#1a1b29", color_text: "#f4f4f5", color_muted: "#a1a1aa",
        color_primary: "#6366f1", color_secondary: "#06b6d4", nav_bg: "#0f0f17", nav_text: "#f4f4f5",
        radius: "md", shadow: "lg"
      }
    };

    const form = presetSel.closest("form");
    if (!form) return;
    const set = (name, value) => {
      const el = form.querySelector(`[name="${name}"]`);
      if (!el) return;
      el.value = value;
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
    };

    on(presetSel, "change", () => {
      const p = PRESETS[presetSel.value];
      if (!p) return;
      Object.entries(p).forEach(([k, v]) => set(k, v));
    });
  };

  // =============================
  // Live Theme Preview
  // =============================
  const initThemePreview = () => {
    const preview = $("#themePreview");
    const header = $("#previewHeader");
    const title = $("#previewTitle");
    const cta = $("#previewCta");
    if (!preview || !header) return;

    const form = document.querySelector('form input[name="section"][value="theme"]')?.closest("form");
    if (!form) return;
    const F = (name) => form.querySelector(`[name="${name}"]`);

    const fields = {
      color_bg: F("color_bg"), color_surface: F("color_surface"), color_text: F("color_text"),
      color_muted: F("color_muted"), color_primary: F("color_primary"), color_secondary: F("color_secondary"),
      font_body: F("font_body"), font_heading: F("font_heading"),
      radius: F("radius"), shadow: F("shadow"), container: F("container"),
      nav_bg: F("nav_bg"), nav_text: F("nav_text"),
      banner_title: F("banner_title"), banner_subtitle: F("banner_subtitle")
    };

    const setVar = (name, val) => { if (val != null && val !== "") preview.style.setProperty(name, val); };

    function applyColors() {
      setVar("--bg", fields.color_bg?.value);
      setVar("--surface", fields.color_surface?.value);
      setVar("--text", fields.color_text?.value);
      setVar("--muted", fields.color_muted?.value);
      setVar("--brand", fields.color_primary?.value);
      setVar("--brand-2", fields.color_secondary?.value);
      setVar("--nav-bg", fields.nav_bg?.value);
      setVar("--nav-text", fields.nav_text?.value);
      const cs = getComputedStyle(preview);
      header.style.backgroundColor = cs.getPropertyValue("--nav-bg");
      header.style.color = cs.getPropertyValue("--nav-text");
    }

    function applyTypography() {
      if (fields.font_body?.value) preview.style.setProperty("--font-body", fields.font_body.value);
      if (fields.font_heading?.value) preview.style.setProperty("--font-heading", fields.font_heading.value);
    }

    function applyLayout() {
      const radiusMap = { none: "0px", sm: "6px", md: "12px", lg: "16px", xl: "24px" };
      const shadowMap = {
        none: "none",
        sm: "0 2px 8px rgba(0,0,0,.05)",
        md: "0 6px 20px rgba(0,0,0,.08)",
        lg: "0 12px 40px rgba(0,0,0,.12)"
      };

      const containerMap = { lg: "1140px", xl: "1320px" };
      setVar("--radius", radiusMap[fields.radius?.value] || "16px");
      setVar("--shadow", shadowMap[fields.shadow?.value] || "0 6px 20px rgba(0,0,0,.08)");
      setVar("--container-max", containerMap[fields.container?.value] || "1140px");
    }

    const update = debounce(() => {
      applyColors();
      applyTypography();
      applyLayout();

      // Guard: only call if present
      if (typeof window !== "undefined" && typeof window.applyHeaderStyle === "function") {
        window.applyHeaderStyle();
      }

      if (fields.banner_title && fields.banner_title.value && title) {
        title.textContent = fields.banner_title.value;
      }
      if (cta) {
        cta.style.boxShadow = getComputedStyle(preview).getPropertyValue("--shadow");
      }
    }, 10);

    // Wire changes
    Object.values(fields).forEach(el => { if (!el) return; on(el, "input", update); on(el, "change", update); });

    update();
  };

  // =============================
  // File Dropzone (stable + previews + remove)
  // =============================
  function initDropzone(root, opts = {}) {
    const allowPrimary = opts.allowPrimary ?? true;
    const dz = typeof root === "string" ? document.querySelector(root) : root;
    if (!dz) return;

    const input = dz.querySelector('input[type="file"]');
    if (!input) {
      console.warn("initDropzone: no file input inside", dz);
      return;
    }

    // Options
    const MAX_FILES = opts.maxFiles ?? 12;
    const MAX_MB = opts.maxMB ?? 10;
    const ACCEPT = opts.accept ?? /^image\/(png|jpe?g|webp)$/i;

    // Optional preview container
    const previewRoot = typeof opts.preview === "string"
      ? document.querySelector(opts.preview)
      : (opts.preview || null);

    // Keep track of object URLs for cleanup
    const objectURLs = new Map(); // key: file.name + size + lastModified > url

    const stop = (e) => { e.preventDefault(); e.stopPropagation(); };

    const keyOf = (f) => `${f.name}:${f.size}:${f.lastModified}`;

    const revokeAll = () => {
      objectURLs.forEach(url => URL.revokeObjectURL(url));
      objectURLs.clear();
    };

    const buildList = (existing, incoming, { merge }) => {
      const dt = new DataTransfer();
      if (merge && existing && existing.length) {
        Array.from(existing).forEach(f => dt.items.add(f));
      }
      Array.from(incoming || []).forEach(f => dt.items.add(f));
      return dt.files;
    };

    const sanitize = (list) => {
      const out = [];
      for (const f of list) {
        if (!ACCEPT.test(f.type)) continue;
        if (f.size > MAX_MB * 1024 * 1024) continue;
        out.push(f);
        if (out.length >= MAX_FILES) break;
      }
      return out;
    };

    const renderPreviews = () => {
      if (!previewRoot) return;
      // Clear previous DOM and URLs
      previewRoot.innerHTML = "";
      revokeAll();

      const files = input.files ? Array.from(input.files) : [];
      if (!files.length) {
        previewRoot.classList.remove("has-items");
        return;
      }
      previewRoot.classList.add("has-items");

      files.forEach((file) => {
        const url = URL.createObjectURL(file);
        objectURLs.set(keyOf(file), url);

        const item = document.createElement("figure");
        item.className = "dz-thumb";

        if (allowPrimary) {
          const star = document.createElement("button");
          star.type = "button";
          star.className = "dz-star";
          star.title = "Make primary";
          star.textContent = "★";
          star.addEventListener("click", () => {
            const grid = previewRoot;
            grid.querySelectorAll(".dz-thumb").forEach(el => {
              el.classList.remove("is-primary");
              el.querySelectorAll(".dz-badge").forEach(b => b.remove()); // remove old badges
            });
            item.classList.add("is-primary");

            const all = Array.from(grid.querySelectorAll(".dz-thumb"));
            const idx = all.indexOf(item);
            const hidNew = document.getElementById("primary_new_index");
            const hidOld = document.getElementById("primary_existing_id");
            if (hidNew) hidNew.value = String(idx);
            if (hidOld) hidOld.value = "";

            if (!item.querySelector(".dz-badge")) {
              const b = document.createElement("span");
              b.className = "dz-badge"; b.textContent = "Primary";
              item.appendChild(b);
            }
          });
          item.appendChild(star);
        }

        const img = document.createElement("img");
        img.src = url; img.alt = file.name; img.loading = "lazy";

        const cap = document.createElement("figcaption");
        cap.className = "dz-meta";

        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "dz-remove";
        remove.setAttribute("aria-label", `Remove ${file.name}`);
        remove.textContent = "X";
        remove.addEventListener("click", () => {
          // build a new FileList without this file
          const dt = new DataTransfer();
          const targetKey = keyOf(file);
          Array.from(input.files).forEach(f => {
            if (keyOf(f) !== targetKey) dt.items.add(f);
          });
          input.files = dt.files;

          // cleanup URL, clear primary if needed, and re-render
          const u = objectURLs.get(targetKey);
          if (u) URL.revokeObjectURL(u);
          objectURLs.delete(targetKey);

          if (item.classList.contains("is-primary")) {
            const hidNew = document.getElementById("primary_new_index");
            if (hidNew) hidNew.value = "";
          }

          renderPreviews();
        });

        item.appendChild(img);
        item.appendChild(remove);
        item.appendChild(cap);
        previewRoot.appendChild(item);
      });
    };

    const applyFiles = (newFiles, { merge = true } = {}) => {
      const filtered = sanitize(newFiles);
      const combined = buildList(merge ? input.files : null, filtered, { merge });
      input.files = combined;
      dz.classList.toggle("has-files", input.files.length > 0);
      dz.classList.add("dragover");
      setTimeout(() => dz.classList.remove("dragover"), 160);
      renderPreviews();
    };

    // Click background to open file dialog
    dz.addEventListener("click", (e) => {
      if (e.target.closest("a,button,input,label,select,textarea,[data-no-filepick]")) return;
      e.preventDefault();
      input.click();
    });

    // Drag & drop
    ["dragenter", "dragover"].forEach((ev) =>
      dz.addEventListener(ev, (e) => { stop(e); dz.classList.add("dragover"); })
    );
    ["dragleave", "dragend", "drop"].forEach((ev) =>
      dz.addEventListener(ev, (e) => { stop(e); dz.classList.remove("dragover"); })
    );
    dz.addEventListener("drop", (e) => {
      const files = e.dataTransfer?.files;
      if (files && files.length) applyFiles(files, { merge: true });
    });

    // Native picker
    input.addEventListener("change", () => {
      // Replace with latest user selection (no merging here)
      applyFiles(input.files, { merge: false });
      // Optional: fire a lightweight event if something else listens
      input.dispatchEvent(new Event("input", { bubbles: true }));
    });

    // Clean URLs if the form navigates away
    window.addEventListener("beforeunload", revokeAll);
  }

  // =============================
  // Logo/Banner Static Preview Helpers
  // =============================
  function appendStaticPreview(root, { url, id, primary = false, allowPrimary = true }) {
    const box = (typeof root === "string") ? document.querySelector(root) : root;
    if (!box) return;
    const fig = document.createElement("figure");
    fig.className = "dz-thumb" + (primary ? " is-primary" : "");
    if (id != null) fig.dataset.imageId = String(id);
    const img = document.createElement("img");
    img.src = url; img.alt = "";
    fig.appendChild(img);
    if (allowPrimary) {
      const star = document.createElement("button");
      star.type = "button";
      star.className = "dz-star";
      star.title = "Make primary";
      star.textContent = "★";
      star.addEventListener("click", () => {
        box.querySelectorAll(".dz-thumb").forEach(el => {
          el.classList.remove("is-primary");
          el.querySelectorAll(".dz-badge").forEach(b => b.remove());
        });
        fig.classList.add("is-primary");
        const hid = document.getElementById("primary_existing_id");
        if (hid) hid.value = id || "";
        const h2 = document.getElementById("primary_new_index");
        if (h2) h2.value = "";
        if (!fig.querySelector(".dz-badge")) {
          const badge = document.createElement("span");
          badge.className = "dz-badge"; badge.textContent = "Primary";
          fig.appendChild(badge);
        }
      });
      fig.appendChild(star);
    }
    if (primary) {
      const badge = document.createElement("span");
      badge.className = "dz-badge"; badge.textContent = "Primary";
      fig.appendChild(badge);
    }
    box.appendChild(fig);
  }
  function preloadSinglePreview(containerSelector) {
    const box = document.querySelector(containerSelector);
    if (!box) return;
    const url = box.getAttribute("data-existing-url");
    if (!url) return;
    appendStaticPreview(box, { url, id: null, primary: true, allowPrimary: false });
  }

  // =============================
  // Vendor Remove Store confirm gate
  // =============================
  document.addEventListener('DOMContentLoaded', function () {
    const form = document.querySelector('form[data-store-name]');
    if (!form) return;
    const storeName = form.getAttribute('data-store-name');
    const confirmInput = form.querySelector('[name="confirm_name"]');
    const ackCheckbox = form.querySelector('[name="ack"]');
    const deleteBtn = document.getElementById('deleteBtn');

    function checkEnable() {
      const nameOk = confirmInput && confirmInput.value.trim() === storeName;
      const ackOk = ackCheckbox && ackCheckbox.checked;
      if (deleteBtn) deleteBtn.disabled = !(nameOk && ackOk);
    }

    confirmInput?.addEventListener('input', checkEnable);
    ackCheckbox?.addEventListener('change', checkEnable);
    checkEnable();
  });

  // =============================
  // Vendor Register toggle
  // =============================
  const initVendorRegisterToggle = () => {
    const toggle = $("#createStore");
    const fields = $("#storeFields");
    if (!toggle || !fields) return;
    const sync = () => { fields.style.display = toggle.checked ? "" : "none"; };
    on(toggle, "change", sync);
    sync();
  };

  // =============================
  // Vendor X (Twitter) Settings UI (clean version)
  // =============================
  const initVendorXSettings = () => {
    const settingsForm = document.querySelector("#x-settings-form");
    if (!settingsForm) return;

    // Inputs
    const fieldEnabled = document.querySelector("#id_x_enabled");
    const fieldUseOwnApp = document.querySelector("#id_x_use_vendor_app");

    // Regions (current template only)
    const regionIntegrationBody = document.querySelector("#integration-body");
    const regionVendorApp = document.querySelector("#vendor-app-region");
    const credsForm = document.querySelector("#x-credentials-form");

    // If "Update credentials" button exists, creds already saved
    const btnShowUpdate = document.querySelector("#btn-show-update-creds");
    const hasSavedCreds = !!btnShowUpdate;

    const isChecked = (el) => !!(el && el.checked);
    const setVisible = (el, show) => { if (el) el.style.display = show ? "" : "none"; };
    const hasErrors = (el) => !!(el && el.querySelector(".invalid-feedback, .is-invalid"));

    // Confirm delete for the action-based delete button
    document.querySelectorAll('form').forEach((f) => {
      const isDelete = !!f.querySelector('input[name="action"][value="delete_credentials"]');
      if (isDelete && !f.__wiredConfirm) {
        f.__wiredConfirm = true;
        f.addEventListener("submit", (e) => {
          if (!confirm("Delete your saved X API credentials? This cannot be undone.")) {
            e.preventDefault();
          }
        });
      }
    });

    function refreshIntegration() {
      const on = isChecked(fieldEnabled);
      setVisible(regionIntegrationBody, on);
      if (!on) setVisible(regionVendorApp, false);
    }

    function refreshVendorApp() {
      const integrationOn = isChecked(fieldEnabled);
      const useOwn = isChecked(fieldUseOwnApp);
      setVisible(regionVendorApp, integrationOn && useOwn);

      if (!(integrationOn && useOwn)) return;

      // If creds already saved, keep the creds form hidden until Update is clicked
      if (hasSavedCreds && btnShowUpdate) {
        setVisible(credsForm, false);
      } else {
        setVisible(credsForm, true);
      }
    }

    // Wire events
    fieldEnabled && fieldEnabled.addEventListener("change", () => { refreshIntegration(); refreshVendorApp(); });
    fieldUseOwnApp && fieldUseOwnApp.addEventListener("change", refreshVendorApp);

    // Initial paint
    refreshIntegration();
    refreshVendorApp();

    // If server returned validation errors, ensure creds form is visible
    if (hasErrors(credsForm)) {
      setVisible(regionIntegrationBody, true);
      setVisible(regionVendorApp, true);
      setVisible(credsForm, true);
      if (fieldUseOwnApp && !fieldUseOwnApp.checked) fieldUseOwnApp.checked = true;
    }

    // Browser-local time formatting for: <time datetime="...ISO..." data-local-time></time>
    (function localizeTimes(root) {
      const nodes = (root || document).querySelectorAll('time[data-local-time], [data-local-time][datetime]');
      if (!nodes.length) return;
      const fmt = new Intl.DateTimeFormat(undefined, {
        year: "numeric", month: "short", day: "2-digit",
        hour: "numeric", minute: "2-digit", timeZoneName: "short"
      });
      nodes.forEach((el) => {
        const iso = el.getAttribute("datetime") || el.dateTime || el.textContent;
        const d = new Date(iso);
        if (!isNaN(d)) el.textContent = fmt.format(d);
      });
    })(document);
  };

  // Reveal update creds inputs when button clicked
  document.addEventListener("click", function (e) {
    const btn = e.target.closest("#btn-show-update-creds");
    if (!btn) return;
    const form = document.getElementById("x-credentials-form");
    if (form) form.style.display = "";
  });

  // =============================
  // Boot
  // =============================
  function initProductGalleryManage() {
    const gallery = document.querySelector('.product-gallery.manage');
    if (!gallery) return;
    const stage = gallery.querySelector('.pg-stage');
    const thumbs = gallery.querySelector('.pg-thumbs');
    if (!stage || !thumbs) return;
    const deleteHidden = document.querySelector('input[name="delete_image_ids"]');
    const fileInput = document.querySelector('[data-image-input]');
    // If template couldn't inject the attribute, add it programmatically
    if (!document.querySelector('[data-image-input]')) {
      const possible = document.querySelector('input[type="file"][name$="images"]');
      if (possible) possible.setAttribute('data-image-input', '1');
    }
    const fileInputResolved = document.querySelector('[data-image-input]');
    const pendingDelete = new Set();

    const ensureIndicator = (label) => {
      let ind = label.querySelector('.primary-indicator');
      if (!ind) {
        ind = document.createElement('span');
        ind.className = 'primary-indicator';
        ind.style.display = 'none';
        label.appendChild(ind);
      }
      return ind;
    };

    const syncDeleteHidden = () => { if (deleteHidden) deleteHidden.value = Array.from(pendingDelete).join(','); };
    const ensurePrimary = () => {
      if (!stage.querySelector('input[type="radio"][name="primary_image"]:checked')) {
        const first = stage.querySelector('input[type="radio"][name="primary_image"]');
        if (first) first.checked = true;
      }
    };

    const refreshBadges = () => {
      stage.querySelectorAll('input[type="radio"][name="primary_image"]').forEach(r => {
        const label = stage.querySelector('label.pg-item[for="' + r.id + '"]');
        if (!label) return;
        const indicator = ensureIndicator(label);
        const isChecked = r.checked;
        const isInitial = label.dataset.initialPrimary === '1';
        if (isChecked && isInitial) {
          indicator.style.display = 'inline-flex';
          indicator.textContent = 'Primary';
          label.classList.remove('will-be-primary');
        } else if (isChecked && !isInitial) {
          indicator.style.display = 'inline-flex';
          indicator.textContent = 'Save as Primary Image';
          label.classList.add('will-be-primary');
        } else if (isInitial) {
          indicator.style.display = 'inline-flex';
          indicator.textContent = 'Primary';
          label.classList.remove('will-be-primary');
        } else {
          indicator.style.display = 'none';
          label.classList.remove('will-be-primary');
        }
      });
    };

    gallery.addEventListener('change', e => {
      if (e.target.matches('input[type="radio"][name="primary_image"]')) refreshBadges();
    });
    refreshBadges();

    // Deletion handler
    gallery.addEventListener('click', e => {
      const del = e.target.closest('.pg-delete');
      if (!del) return;
      e.preventDefault();
      const wrap = del.closest('.pg-wrap');
      const existingId = del.getAttribute('data-image-id') || wrap?.getAttribute('data-image-id');
      const newIndex = del.getAttribute('data-new-index');
      const wasPrimary = !!wrap?.querySelector('input[type="radio"][name="primary_image"]:checked');
      if (existingId) {
        if (confirm('Delete this image?')) {
          pendingDelete.add(existingId);
          syncDeleteHidden();
          wrap && wrap.remove();
          const thumb = thumbs.querySelector('label.pg-thumb[for="pg-' + existingId + '"]');
          thumb && thumb.remove();
          if (wasPrimary) ensurePrimary();
        }
      } else if (newIndex !== null) {
        const idx = parseInt(newIndex, 10);
        if (!isNaN(idx) && fileInput?.files?.length) {
          const dt = new DataTransfer();
          Array.from(fileInput.files).forEach((f, i) => { if (i !== idx) dt.items.add(f); });
          fileInput.files = dt.files;
        }
        wrap && wrap.remove();
        const t = thumbs.querySelector('[for="' + (wrap?.querySelector('input')?.id || '') + '"]');
        t && t.remove();
        if (wasPrimary) ensurePrimary();
      }
      refreshBadges();
    });

    // Handle new uploads (append live previews + thumbnails)
    const uploadInput = fileInputResolved || document.querySelector('input[name="images"]');
    if (uploadInput) {
      const buildNewPreview = (file, idx, timestamp) => {
        const uid = `pg-new-${timestamp}-${idx}`;
        const wrap = document.createElement('div');
        wrap.className = 'pg-wrap';
        wrap.dataset.new = '1';
        wrap.setAttribute('data-image-wrapper', '');
        const radio = document.createElement('input');
        radio.type = 'radio';
        radio.name = 'primary_image';
        radio.id = uid;
        radio.dataset.initialPrimary = '0';
        const label = document.createElement('label');
        label.className = 'pg-item';
        label.setAttribute('for', uid);
        label.dataset.initialPrimary = '0';
        const img = document.createElement('img');
        img.className = 'pg-img rounded w-100 h-100';
        img.alt = file.name;
        img.src = URL.createObjectURL(file);
        const indicator = document.createElement('span');
        indicator.className = 'primary-indicator';
        indicator.style.display = 'none';
        const delBtn = document.createElement('button');
        delBtn.type = 'button';
        delBtn.className = 'pg-delete'; // JS-only removal for unsaved images
        delBtn.setAttribute('aria-label', 'Remove new image');
        delBtn.innerHTML = '&times;';
        delBtn.setAttribute('data-new-index', idx);
        label.appendChild(img);
        label.appendChild(indicator);
        label.appendChild(delBtn);
        wrap.appendChild(radio);
        wrap.appendChild(label);
        stage.appendChild(wrap);
        // Thumbnail
        const thumbLabel = document.createElement('label');
        thumbLabel.className = 'pg-thumb';
        thumbLabel.setAttribute('for', uid);
        thumbLabel.dataset.new = '1';
        const timg = document.createElement('img');
        timg.src = img.src; timg.alt = file.name; timg.className = 'img-thumbnail';
        thumbLabel.appendChild(timg);
        thumbs.appendChild(thumbLabel);
        return radio;
      };

      uploadInput.addEventListener('change', () => {
        const files = Array.from(uploadInput.files || []);
        const ts = Date.now();
        // Remove previously added (unsaved) previews so list matches selection
        stage.querySelectorAll('.pg-wrap[data-new="1"]').forEach(n => n.remove());
        thumbs.querySelectorAll('.pg-thumb[data-new="1"]').forEach(n => n.remove());
        let firstNewRadio = null;
        files.forEach((file, idx) => {
          const r = buildNewPreview(file, idx, ts);
          if (idx === 0) firstNewRadio = r;
        });
        // If no existing selection, select first new file
        if (!stage.querySelector('input[type="radio"][name="primary_image"]:checked') && firstNewRadio) {
          firstNewRadio.checked = true;
        }
        refreshBadges();
      });
    }

    // Fallback for browsers lacking :has support
    if (!(window.CSS && CSS.supports('selector(:has(*))'))) {
      const applyActive = () => {
        stage.querySelectorAll('.pg-item').forEach(l => l.classList.remove('is-active'));
        const checked = stage.querySelector('input[type="radio"][name="primary_image"]:checked');
        if (checked) {
          const lab = stage.querySelector('label.pg-item[for="' + checked.id + '"]');
          if (lab) lab.classList.add('is-active');
        }
      };
      gallery.classList.add('no-has');
      gallery.addEventListener('change', e => { if (e.target.matches('input[type="radio"][name="primary_image"]')) applyActive(); });
      applyActive();
    }
  }

  ready(() => {
    initTabs();
    initDropzone("#logoDrop", { maxFiles: 1, maxMB: 5, preview: "#logoPreviews", allowPrimary: false });
    initDropzone("#bannerDrop", { maxFiles: 1, maxMB: 8, preview: "#bannerPreviews", allowPrimary: false });
    preloadSinglePreview("#logoPreviews");
    preloadSinglePreview("#bannerPreviews");

    initThemePresets();
    initThemePreview();
    initVendorRegisterToggle();

    // Manage-mode gallery (radio + thumbs)
    initProductGalleryManage();

    // Vendor X (Twitter) settings UI
    initVendorXSettings();
  });
})();
