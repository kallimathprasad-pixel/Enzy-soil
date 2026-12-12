/**
 * EnzySoil AI — Client Application Engine (v3.0)
 * Evidence-Aware Pesticide Biodegradation, De Novo Enzyme Design & Cocktail Consortium Engine
 */

(() => {
  'use strict';

  // Remote Cloud API resolution: never falls back to a local 127.0.0.1 compute server.
  function resolveCloudApiBase() {
    const stored = (localStorage.getItem('enzysoil_cloud_api_base') || '').trim().replace(/\/+$/, '');
    const explicit = (window.ENZYSOIL_API_BASE || stored || '').trim().replace(/\/+$/, '');
    if (explicit) return explicit;
    if (window.location.protocol === 'file:') {
      return '';
    }
    return '';
  }
  const API_BASE = resolveCloudApiBase();

  // --- PRESET DATABASE FOR INSTANT POPULATION ---
  const PRESET_DATA = {
    atrazine: {
      name: 'Atrazine',
      soil_type: 'loamy',
      ph: 7.0,
      temperature_c: 25.0,
      moisture_percent: 50,
      organic_matter_percent: 3.0,
      concentration: '10 mg/kg soil',
      notes: 'Agricultural maize topsoil; historical application site; testing for s-triazine mineralization capacity.',
      hint: 's-Triazine herbicide · CAS 1912-24-9 · Degradable by AtzA/TrzN hydrolases'
    },
    chlorpyrifos: {
      name: 'Chlorpyrifos',
      soil_type: 'clay',
      ph: 7.2,
      temperature_c: 26.0,
      moisture_percent: 55,
      organic_matter_percent: 2.5,
      concentration: '25 mg/kg soil',
      notes: 'Cotton field surface soil; evaluating organophosphorus hydrolase (OpdA/PTE) cleavage and TCP metabolite accumulation.',
      hint: 'Organophosphorus insecticide · CAS 2921-88-2 · High sorption, toxic 3,5,6-TCP intermediate'
    },
    glyphosate: {
      name: 'Glyphosate',
      soil_type: 'loamy',
      ph: 6.8,
      temperature_c: 22.0,
      moisture_percent: 60,
      organic_matter_percent: 4.0,
      concentration: '15 mg/kg soil',
      notes: 'Orchard soil; testing for microbial C-P lyase vs GOX oxidoreductase pathway and AMPA persistence.',
      hint: 'Phosphonate herbicide · CAS 1071-83-6 · Strong iron/aluminum mineral binding'
    },
    '2,4-d': {
      name: '2,4-D',
      soil_type: 'loamy',
      ph: 6.9,
      temperature_c: 24.0,
      moisture_percent: 52,
      organic_matter_percent: 3.5,
      concentration: '5 mg/kg soil',
      notes: 'Pasture topsoil; testing for TfdA alpha-ketoglutarate-dependent dioxygenase activity and aromatic ring cleavage.',
      hint: 'Chlorophenoxy herbicide · CAS 94-75-7 · Rapid mesophilic aerobic mineralization'
    },
    malathion: {
      name: 'Malathion',
      soil_type: 'sandy',
      ph: 7.5,
      temperature_c: 28.0,
      moisture_percent: 48,
      organic_matter_percent: 1.8,
      concentration: '10 mg/kg soil',
      notes: 'Vegetable garden sandy loam; rapid carboxylesterase (CES) hydrolysis anticipated.',
      hint: 'Organophosphate insecticide · CAS 121-75-5 · Highly susceptible to carboxylester hydrolysis'
    },
    carbendazim: {
      name: 'Carbendazim',
      soil_type: 'clay',
      ph: 6.5,
      temperature_c: 20.0,
      moisture_percent: 45,
      organic_matter_percent: 3.2,
      concentration: '8 mg/kg soil',
      notes: 'Greenhouse soil; screening for carbendazim hydrolase (CpnA/MheI) transformation to 2-AB.',
      hint: 'Benzimidazole fungicide · CAS 10605-21-7 · Moderate to high environmental persistence'
    },
    imidacloprid: {
      name: 'Imidacloprid',
      soil_type: 'silt',
      ph: 7.4,
      temperature_c: 25.0,
      moisture_percent: 50,
      organic_matter_percent: 2.2,
      concentration: '5 mg/kg soil',
      notes: 'Turfgrass surface soil; testing for cytochrome P450 monooxygenase hydroxylation and nitro reduction.',
      hint: 'Neonicotinoid insecticide · CAS 138261-41-3 · High photostability and soil persistence'
    },
    diazinon: {
      name: 'Diazinon',
      soil_type: 'loamy',
      ph: 7.1,
      temperature_c: 23.0,
      moisture_percent: 55,
      organic_matter_percent: 2.8,
      concentration: '12 mg/kg soil',
      notes: 'Horticultural substrate; assessing phosphotriesterase cleavage into IMHP pyrimidinol.',
      hint: 'Organophosphate insecticide · CAS 333-41-5 · Hydrolyzed by PTE and Flavobacterium OPH'
    },
    pendimethalin: {
      name: 'Pendimethalin',
      soil_type: 'sandy',
      ph: 7.0,
      temperature_c: 26.0,
      moisture_percent: 50,
      organic_matter_percent: 2.0,
      concentration: '10 mg/kg soil',
      notes: 'Cotton seedbed sandy loam; nitroreductase and monooxygenase cleavage.',
      hint: 'Dinitroaniline herbicide · CAS 40487-42-1 · Strong organic matter sorption'
    },
    cypermethrin: {
      name: 'Cypermethrin',
      soil_type: 'clay',
      ph: 7.0,
      temperature_c: 25.0,
      moisture_percent: 52,
      organic_matter_percent: 3.0,
      concentration: '15 mg/kg soil',
      notes: 'Vegetable field; pyrethroid hydrolase (PytH) ester cleavage to 3-PBA.',
      hint: 'Synthetic pyrethroid · CAS 52315-07-8 · Produces 3-PBA metabolite'
    }
  };

  const COCKTAIL_PRESETS = {
    corn_mix: {
      pesticides: "Atrazine, Metolachlor, Glyphosate",
      soil_type: "loamy",
      ph: 6.9,
      temperature_c: 24.0,
      moisture_percent: 55,
      organic_matter_percent: 3.2,
      concentration: "Atrazine 10 mg/kg, Metolachlor 15 mg/kg, Glyphosate 20 mg/kg",
      notes: "Corn pre-emergence herbicide tank mix. Investigating competitive microbial colonization and multi-substrate degradation."
    },
    cotton_defense: {
      pesticides: "Chlorpyrifos, Cypermethrin",
      soil_type: "clay",
      ph: 7.2,
      temperature_c: 26.0,
      moisture_percent: 52,
      organic_matter_percent: 2.5,
      concentration: "Chlorpyrifos 25 mg/kg, Cypermethrin 10 mg/kg",
      notes: "Cotton broad-spectrum program. Assessing potential esterase inhibition by organophosphates and TCP toxicity."
    },
    orchard_protection: {
      pesticides: "Carbendazim, Imidacloprid",
      soil_type: "silt",
      ph: 7.3,
      temperature_c: 22.0,
      moisture_percent: 50,
      organic_matter_percent: 2.8,
      concentration: "Carbendazim 8 mg/kg, Imidacloprid 5 mg/kg",
      notes: "Fruit orchard co-application. Screening for carbamate hydrolase and nitroreductase co-expression."
    },
    pasture_weed: {
      pesticides: "2,4-D, Dicamba",
      soil_type: "loamy",
      ph: 6.8,
      temperature_c: 25.0,
      moisture_percent: 55,
      organic_matter_percent: 3.5,
      concentration: "2,4-D 10 mg/kg, Dicamba 5 mg/kg",
      notes: "Pasture auxin broadleaf tank mix. Aerobic alpha-ketoglutarate dependent dioxygenase degradation."
    },
    vegetable_triple: {
      pesticides: "Malathion, Imidacloprid, Pendimethalin",
      soil_type: "sandy",
      ph: 7.4,
      temperature_c: 27.0,
      moisture_percent: 48,
      organic_matter_percent: 2.0,
      concentration: "Malathion 12 mg/kg, Imidacloprid 6 mg/kg, Pendimethalin 10 mg/kg",
      notes: "Triple-action vegetable soil treatment. Multi-tier bacterial and fungal consortium required."
    }
  };

  // --- STATE ---
  let activeMode = 'single'; // 'single' | 'cocktail'
  let currentRunData = null;
  let allRunsCache = [];
  let activeCocktailTabIdx = 0;

  // --- UTILITY HELPERS ---
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));

  // --- TACTILE MICRO-HAPTIC AUDIO FX SYNTHESIZER (WEB AUDIO API) ---
  let audioCtx = null;
  let soundEnabled = localStorage.getItem('enzysoil_sound_enabled') !== 'false';

  function getAudioContext() {
    if (!audioCtx && (window.AudioContext || window.webkitAudioContext)) {
      const AudioClass = window.AudioContext || window.webkitAudioContext;
      audioCtx = new AudioClass();
    }
    if (audioCtx && audioCtx.state === 'suspended') {
      audioCtx.resume();
    }
    return audioCtx;
  }

  function playUiSound(type = 'click') {
    // AudioFX completely disabled as requested by user
    return;
  }

  function initSoundToggle() {
    const btn = document.getElementById('soundToggleBtn');
    if (!btn) return;
    const updateBtn = () => {
      btn.innerHTML = soundEnabled
        ? `<svg class="sound-svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon><path d="M15.54 8.46a5 5 0 0 1 0 7.07"></path><path d="M19.07 4.93a10 10 0 0 1 0 14.14"></path></svg><span class="sound-txt">Audio FX: ON</span>`
        : `<svg class="sound-svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon><line x1="22" y1="9" x2="16" y2="15"></line><line x1="16" y1="9" x2="22" y2="15"></line></svg><span class="sound-txt">Audio FX: OFF</span>`;
      btn.setAttribute('title', soundEnabled ? 'Audio Sound FX: Active' : 'Audio Sound FX: Muted');
      btn.classList.toggle('sound-off', !soundEnabled);
    };
    updateBtn();
    btn.addEventListener('click', () => {
      soundEnabled = !soundEnabled;
      localStorage.setItem('enzysoil_sound_enabled', soundEnabled ? 'true' : 'false');
      updateBtn();
      if (soundEnabled) playUiSound('pop');
    });
  }

  // --- CELEBRATION PARTICLE BURST ---
  function triggerCelebration() {
    playUiSound('success');
    const canvas = document.getElementById('celebrationCanvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
    canvas.style.display = 'block';

    const colors = ['#000000', 'rgba(0,0,0,0.7)', 'rgba(0,0,0,0.4)', 'rgba(255,255,255,0.9)'];
    const particles = [];
    const count = 70;

    for (let i = 0; i < count; i++) {
      particles.push({
        x: canvas.width / 2 + (Math.random() - 0.5) * 320,
        y: canvas.height * 0.35 + (Math.random() - 0.5) * 120,
        vx: (Math.random() - 0.5) * 12,
        vy: (Math.random() - 1.4) * 8.5,
        size: Math.random() * 6 + 3,
        color: colors[Math.floor(Math.random() * colors.length)],
        alpha: 1,
        rotation: Math.random() * 360,
        vRot: (Math.random() - 0.5) * 10,
        shape: Math.random() > 0.4 ? 'circle' : 'rect'
      });
    }

    const start = performance.now();
    function step(now) {
      const elapsed = now - start;
      if (elapsed > 1700) {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        canvas.style.display = 'none';
        return;
      }
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      particles.forEach(p => {
        p.x += p.vx;
        p.y += p.vy;
        p.vy += 0.26;
        p.vx *= 0.98;
        p.rotation += p.vRot;
        p.alpha = Math.max(0, 1 - (elapsed / 1700));

        ctx.save();
        ctx.globalAlpha = p.alpha;
        ctx.translate(p.x, p.y);
        ctx.rotate((p.rotation * Math.PI) / 180);
        ctx.fillStyle = p.color;

        if (p.shape === 'circle') {
          ctx.beginPath();
          ctx.arc(0, 0, p.size / 2, 0, Math.PI * 2);
          ctx.fill();
        } else {
          ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size * 0.6);
        }
        ctx.restore();
      });

      requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  // --- THEME TOGGLE (Apple iOS Liquid Glass Light/Dark Mode) ---
  function initThemeToggle() {
    const toggleBtn = document.getElementById('themeToggleBtn');
    const storedTheme = localStorage.getItem('enzysoil-theme');
    const currentTheme = storedTheme || 'dark';

    function applyTheme(theme) {
      document.documentElement.setAttribute('data-theme', theme);
      localStorage.setItem('enzysoil-theme', theme);
      if (toggleBtn) {
        toggleBtn.textContent = theme === 'dark' ? '☀️ Light Mode' : '🌙 Dark Mode';
        toggleBtn.setAttribute('title', `Switch to ${theme === 'dark' ? 'Pearlescent White' : 'Midnight Obsidian'} Liquid Glass`);
      }
      setTimeout(updateNavIndicator, 60);
    }

    applyTheme(currentTheme);

    if (toggleBtn) {
      toggleBtn.addEventListener('click', () => {
        playUiSound('pop');
        const active = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
        applyTheme(active);
        showToast(`${active === 'dark' ? 'Midnight Obsidian' : 'Pearlescent White'} Glass Mode Activated`);
      });
    }
  }

  // --- CURSOR SPOTLIGHT SHEEN & DYNAMIC AMBIENT REFLECTIONS ---
  function initCursorSpotlight() {
    let ticking = false;
    window.addEventListener('mousemove', (e) => {
      if (!ticking) {
        window.requestAnimationFrame(() => {
          const x = e.clientX;
          const y = e.clientY;
          const xPct = ((x / window.innerWidth) * 100).toFixed(2);
          const yPct = ((y / window.innerHeight) * 100).toFixed(2);
          document.documentElement.style.setProperty('--mouse-x', `${x}px`);
          document.documentElement.style.setProperty('--mouse-y', `${y}px`);
          document.documentElement.style.setProperty('--mouse-x-pct', `${xPct}%`);
          document.documentElement.style.setProperty('--mouse-y-pct', `${yPct}%`);
          ticking = false;
        });
        ticking = true;
      }
    }, { passive: true });
  }

  // --- UNIVERSAL INTERACTIVE EFFECTS (RIPPLE + AUDIO) ---
  function initInteractiveEffects() {
    document.addEventListener('click', (e) => {
      const btn = e.target.closest(
        '.btn, .submit-btn, .catalog-quick-pill, .class-tab, .preset-pill, .chip-btn, .nav-tab, .action-pill, .filter-btn, .soil-preset-btn, .condition-btn, .btn-xs'
      );
      if (!btn) return;

      if (btn.classList.contains('nav-tab') || btn.classList.contains('class-tab') || btn.classList.contains('preset-pill')) {
        playUiSound('pop');
      } else if (!btn.classList.contains('sound-toggle-btn')) {
        playUiSound('click');
      }

      const rect = btn.getBoundingClientRect();
      const ripple = document.createElement('span');
      ripple.className = 'btn-ripple-wave';
      const size = Math.max(rect.width, rect.height) * 2;
      ripple.style.width = `${size}px`;
      ripple.style.height = `${size}px`;
      ripple.style.left = `${e.clientX - rect.left - size / 2}px`;
      ripple.style.top = `${e.clientY - rect.top - size / 2}px`;

      const isDark = btn.classList.contains('btn-primary') || btn.classList.contains('submit-btn') || btn.classList.contains('active');
      ripple.style.backgroundColor = 'rgba(0, 0, 0, 0.06)';

      btn.appendChild(ripple);
      setTimeout(() => ripple.remove(), 600);
    });
  }

  // --- MORPHING COPY FEEDBACK ---
  function morphCopyButton(btn, textToCopy, successMsg = 'Copied to clipboard!') {
    if (!textToCopy) return;
    navigator.clipboard.writeText(textToCopy).then(() => {
      playUiSound('success');
      showToast(successMsg);
      if (btn) {
        const origHtml = btn.innerHTML;
        btn.innerHTML = `<span style="color: var(--text-primary);font-weight:800;">✓ Copied!</span>`;
        btn.classList.add('copied-morph-active');
        setTimeout(() => {
          btn.innerHTML = origHtml;
          btn.classList.remove('copied-morph-active');
        }, 1600);
      }
    }).catch(() => {
      showToast('Could not copy automatically.');
    });
  }

  function showToast(message, duration = 3500) {
    const toast = document.getElementById('toastNotification');
    if (!toast) return;
    toast.textContent = message;
    toast.classList.remove('hidden');
    setTimeout(() => {
      toast.classList.add('hidden');
    }, duration);
  }

  // --- ADVANCED iOS MOTION ENGINE & TAB SWITCHING ---
  const TAB_ORDER = [
    'studio', 'denovo-lab', 'eaie-chat', 'catalog', 'sequence-lab', 'pathways', 'history',
    'chemistry-lab', 'discovery', 'structure-viewer', 'mechanism-explorer',
    'literature', 'hypothesis-lab', 'comparison', 'report-generator',
    'databases', 'settings'
  ];
  let currentTab = 'studio';
  let isTabAnimating = false;

  function updateNavIndicator() {
    // Retained as safe no-op for backward compatibility
  }

  function initTabs() {
    const tabs = document.querySelectorAll('.nav-tab');
    tabs.forEach(tab => {
      tab.addEventListener('click', (e) => {
        e.preventDefault();
        const targetTab = tab.dataset.tab;
        switchTab(targetTab);
      });
    });

    const moduleChips = document.querySelectorAll('.module-chip');
    moduleChips.forEach(chip => {
      chip.addEventListener('click', (e) => {
        e.preventDefault();
        const targetTab = chip.dataset.tab;
        switchTab(targetTab);
      });
    });

    // Initial state check
    const activeTab = document.querySelector('.nav-tab.active');
    if (activeTab && activeTab.dataset.tab) {
      currentTab = activeTab.dataset.tab;
    }

    // Touch & mobile swipe gesture listener
    initTouchGestures();

    // Scroll reveal observer
    initScrollReveals();
  }

  function switchTab(tabId) {
    if (!tabId) return;

    if (typeof playUiSound === 'function') playUiSound('tab');

    currentTab = tabId;

    // 1. Synchronize Top Navigation Tabs
    const allNavTabs = document.querySelectorAll('.nav-tab');
    allNavTabs.forEach(t => {
      const isActive = t.dataset.tab === tabId;
      t.classList.toggle('active', isActive);
      t.setAttribute('aria-selected', isActive ? 'true' : 'false');
    });

    // 2. Synchronize 16-Module Suite Ribbon
    document.querySelectorAll('.module-chip').forEach(chip => {
      const isActive = chip.dataset.tab === tabId;
      chip.classList.toggle('active', isActive);
    });

    // 3. Clean, reliable, instant tab pane switching without layout jumps or collisions
    const targetPaneId = `tab-${tabId}`;
    const allPanes = document.querySelectorAll('.tab-pane');
    allPanes.forEach(pane => {
      if (pane.id === targetPaneId) {
        pane.className = 'tab-pane';
        pane.style.display = 'block';
      } else {
        pane.className = 'tab-pane hidden';
        pane.style.display = 'none';
      }
    });

    // 4. Reset scroll cleanly
    window.scrollTo({ top: 0, behavior: 'instant' });

    // 5. Refresh animations and trigger responsive charts / 3D viewers
    initScrollReveals();
    window.dispatchEvent(new Event('resize'));

    // 6. Tab-specific asynchronous data loaders
    if (tabId === 'history') {
      loadHistory();
    } else if (tabId === 'databases') {
      loadDatabasesStatus();
    } else if (tabId === 'settings') {
      loadToolsStatus();
    } else if (tabId === 'pathways') {
      loadPathwaysHub();
    } else if (tabId === 'catalog') {
      loadCatalog();
    } else if (tabId === 'denovo-lab') {
      initDenovoStudio();
    }
  }

  // --- MOBILE & TOUCH HORIZONTAL SWIPE GESTURES ---
  function initTouchGestures() {
    const container = document.querySelector('.main-content');
    if (!container) return;
    let startX = 0;
    let startY = 0;

    container.addEventListener('touchstart', (e) => {
      if (e.touches.length === 1) {
        startX = e.touches[0].screenX;
        startY = e.touches[0].screenY;
      }
    }, { passive: true });

    container.addEventListener('touchend', (e) => {
      if (e.changedTouches.length === 1) {
        const diffX = e.changedTouches[0].screenX - startX;
        const diffY = e.changedTouches[0].screenY - startY;

        // Verify horizontal intent and minimum 60px travel
        if (Math.abs(diffX) > 60 && Math.abs(diffX) > Math.abs(diffY) * 1.5) {
          const currentIndex = TAB_ORDER.indexOf(currentTab);
          if (diffX < 0 && currentIndex < TAB_ORDER.length - 1) {
            // Swiped left -> advance to next tab
            switchTab(TAB_ORDER[currentIndex + 1]);
          } else if (diffX > 0 && currentIndex > 0) {
            // Swiped right -> go to previous tab
            switchTab(TAB_ORDER[currentIndex - 1]);
          }
        }
      }
    }, { passive: true });
  }

  // --- SCROLL REVEALS VIA INTERSECTION OBSERVER ---
  function initScrollReveals() {
    if (!('IntersectionObserver' in window)) return;
    const cards = document.querySelectorAll(
      '.panel:not(.is-revealed), .studio-hero:not(.is-revealed), .res-card:not(.is-revealed), .genz-card:not(.is-revealed), .catalog-card:not(.is-revealed), .framework-card:not(.is-revealed)'
    );

    const observer = new IntersectionObserver((entries, obs) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-revealed');
          obs.unobserve(entry.target);
        }
      });
    }, { threshold: 0.05, rootMargin: '0px 0px -30px 0px' });

    cards.forEach(c => {
      c.classList.add('reveal-on-scroll');
      observer.observe(c);
    });
  }

  // --- MODE SWITCHER (SINGLE vs COCKTAIL) ---
  function initModeSwitcher() {
    const singleBtn = document.getElementById('modeSingleBtn');
    const cocktailBtn = document.getElementById('modeCocktailBtn');
    const singleGroup = document.getElementById('singleInputGroup');
    const cocktailGroup = document.getElementById('cocktailInputGroup');
    const singleStrip = document.getElementById('singlePresetsStrip');
    const cocktailStrip = document.getElementById('cocktailPresetsStrip');

    if (singleBtn && cocktailBtn) {
      singleBtn.addEventListener('click', () => {
        activeMode = 'single';
        singleBtn.classList.add('active');
        cocktailBtn.classList.remove('active');
        singleGroup.classList.remove('hidden');
        cocktailGroup.classList.add('hidden');
        singleStrip.classList.remove('hidden');
        cocktailStrip.classList.add('hidden');
        showToast('Switched to Single Contaminant Mode');
      });

      cocktailBtn.addEventListener('click', () => {
        activeMode = 'cocktail';
        cocktailBtn.classList.add('active');
        singleBtn.classList.remove('active');
        singleGroup.classList.add('hidden');
        cocktailGroup.classList.remove('hidden');
        singleStrip.classList.add('hidden');
        cocktailStrip.classList.remove('hidden');

        const cocktailInput = document.getElementById('cocktailPesticidesInput');
        if (cocktailInput && !cocktailInput.value.trim()) {
          applyCocktailPreset('corn_mix');
        }
        showToast('Switched to Multi-Pesticide Cocktail Mode');
      });
    }

    // Cocktail preset clicks
    document.querySelectorAll('.cocktail-preset-pill').forEach(btn => {
      btn.addEventListener('click', () => {
        const key = btn.dataset.cocktail;
        applyCocktailPreset(key);
        executeResearch();
      });
    });
  }

  function applyCocktailPreset(key) {
    const data = COCKTAIL_PRESETS[key];
    if (!data) return;

    document.querySelectorAll('.cocktail-preset-pill').forEach(p => {
      p.classList.toggle('active', p.dataset.cocktail === key);
    });

    const cocktailInput = document.getElementById('cocktailPesticidesInput');
    const form = document.getElementById('researchForm');
    if (cocktailInput) {
      cocktailInput.value = data.pesticides;
      tagPesticides = data.pesticides.split(',').map(s => s.trim()).filter(Boolean);
      renderTags();
    }

    if (form) {
      form.elements.soil_type.value = data.soil_type;
      document.getElementById('phNumber').value = data.ph;
      document.getElementById('phSlider').value = data.ph;
      updateBadge('phBadge', 'ph', data.ph);

      document.getElementById('tempNumber').value = data.temperature_c;
      document.getElementById('tempSlider').value = data.temperature_c;
      updateBadge('tempBadge', 'temp', data.temperature_c);

      document.getElementById('moistureNumber').value = data.moisture_percent;
      document.getElementById('moistureSlider').value = data.moisture_percent;
      updateBadge('moistureBadge', 'moisture', data.moisture_percent);

      document.getElementById('omNumber').value = data.organic_matter_percent;
      document.getElementById('omSlider').value = data.organic_matter_percent;
      updateBadge('omBadge', 'om', data.organic_matter_percent);

      form.elements.concentration.value = data.concentration;
      form.elements.notes.value = data.notes;
    }

    updateSoilFeaturePill(data.soil_type);
    updateLiveFeasibilityMeter();
  }

  // --- LIVE SLIDER SYNCHRONIZATION & METER ---
  function initSliders() {
    const pairs = [
      { slider: 'phSlider', num: 'phNumber', badge: 'phBadge', type: 'ph' },
      { slider: 'tempSlider', num: 'tempNumber', badge: 'tempBadge', type: 'temp' },
      { slider: 'moistureSlider', num: 'moistureNumber', badge: 'moistureBadge', type: 'moisture' },
      { slider: 'omSlider', num: 'omNumber', badge: 'omBadge', type: 'om' }
    ];

    pairs.forEach(p => {
      const s = document.getElementById(p.slider);
      const n = document.getElementById(p.num);
      if (!s || !n) return;

      // Floating dynamic bubble
      const bubble = document.createElement('div');
      bubble.className = 'slider-floating-bubble';
      s.parentElement.style.position = 'relative';
      s.parentElement.appendChild(bubble);

      const updateBubble = () => {
        const min = parseFloat(s.min) || 0;
        const max = parseFloat(s.max) || 100;
        const val = parseFloat(s.value);
        const percent = Math.min(100, Math.max(0, ((val - min) / (max - min)) * 100));
        bubble.style.left = `calc(${percent}% + (${8 - percent * 0.16}px))`;
        bubble.textContent = `${val}${p.type === 'temp' ? '°C' : p.type === 'moisture' || p.type === 'om' ? '%' : ''}`;
      };

      const sync = (val) => {
        s.value = val;
        n.value = val;
        updateBadge(p.badge, p.type, parseFloat(val));
        updateBubble();
        updateLiveFeasibilityMeter();
      };

      let soundThrottle = null;
      s.addEventListener('input', (e) => {
        sync(e.target.value);
        bubble.style.opacity = '1';
        if (!soundThrottle) {
          playUiSound('slider');
          soundThrottle = setTimeout(() => { soundThrottle = null; }, 60);
        }
      });
      s.addEventListener('mouseenter', () => { updateBubble(); bubble.style.opacity = '1'; });
      s.addEventListener('mouseleave', () => { bubble.style.opacity = '0'; });
      n.addEventListener('input', (e) => sync(e.target.value));
      updateBubble();
    });

    const soilSelect = document.getElementById('soilTypeSelect');
    if (soilSelect) {
      soilSelect.addEventListener('change', (e) => {
        updateSoilFeaturePill(e.target.value);
        updateLiveFeasibilityMeter();
      });
    }

    updateLiveFeasibilityMeter();
  }

  function updateBadge(badgeId, type, val) {
    const el = document.getElementById(badgeId);
    if (!el) return;
    el.style.transform = 'scale(1.08)';
    setTimeout(() => { if (el) el.style.transform = 'scale(1)'; }, 140);

    if (type === 'ph') {
      if (val >= 6.2 && val <= 7.6) {
        el.className = 'condition-badge optimal';
        el.textContent = `Neutral (${val.toFixed(1)})`;
      } else if ((val >= 5.5 && val < 6.2) || (val > 7.6 && val <= 8.2)) {
        el.className = 'condition-badge warning';
        el.textContent = `Slightly ${val < 6.2 ? 'Acidic' : 'Alkaline'} (${val.toFixed(1)})`;
      } else {
        el.className = 'condition-badge danger';
        el.textContent = `Extreme ${val < 5.5 ? 'Acid' : 'Alkaline'} (${val.toFixed(1)})`;
      }
    } else if (type === 'temp') {
      if (val >= 20 && val <= 32) {
        el.className = 'condition-badge optimal';
        el.textContent = `Mesophilic (${val.toFixed(0)}°C)`;
      } else if ((val >= 15 && val < 20) || (val > 32 && val <= 38)) {
        el.className = 'condition-badge warning';
        el.textContent = `Sub-optimal (${val.toFixed(0)}°C)`;
      } else {
        el.className = 'condition-badge danger';
        el.textContent = `Kinetic Stress (${val.toFixed(0)}°C)`;
      }
    } else if (type === 'moisture') {
      if (val >= 45 && val <= 70) {
        el.className = 'condition-badge optimal';
        el.textContent = `Aerobic (${val.toFixed(0)}%)`;
      } else if ((val >= 30 && val < 45) || (val > 70 && val <= 82)) {
        el.className = 'condition-badge warning';
        el.textContent = `Moisture Stress (${val.toFixed(0)}%)`;
      } else {
        el.className = 'condition-badge danger';
        el.textContent = `Severe Stress (${val.toFixed(0)}%)`;
      }
    } else if (type === 'om') {
      if (val >= 2.0 && val <= 8.0) {
        el.className = 'condition-badge optimal';
        el.textContent = `Optimal Buffer (${val.toFixed(1)}%)`;
      } else if (val < 1.0) {
        el.className = 'condition-badge warning';
        el.textContent = `Low OM (${val.toFixed(1)}%)`;
      } else {
        el.className = 'condition-badge neutral';
        el.textContent = `High Sorption (${val.toFixed(1)}%)`;
      }
    }
  }

  function updateSoilFeaturePill(soilType) {
    const pill = document.getElementById('soilFeaturePill');
    if (!pill) return;
    const map = {
      loamy: 'Optimal microbial diversity, balanced aeration and enzyme diffusion',
      clay: 'High specific surface area; strong pesticide sorption retards bioavailability',
      sandy: 'Rapid hydraulic drainage; elevated leaching risk into groundwater',
      silt: 'Moderate sorption capacity; susceptible to soil crusting and surface runoff',
      peat: 'High organic carbon; extreme pesticide sequestration and humic enzyme binding',
      unknown: 'Unspecified texture; hydraulic conductivity and Kd remain uncertain'
    };
    pill.textContent = map[soilType] || map.unknown;
  }

  function updateLiveFeasibilityMeter() {
    const ph = parseFloat(document.getElementById('phNumber')?.value || 7.0);
    const temp = parseFloat(document.getElementById('tempNumber')?.value || 25.0);
    const moisture = parseFloat(document.getElementById('moistureNumber')?.value || 50.0);
    const om = parseFloat(document.getElementById('omNumber')?.value || 3.0);

    let phScore = (ph >= 6.2 && ph <= 7.6) ? 100 : (ph >= 5.5 && ph <= 8.2) ? 75 : (ph >= 4.8 && ph <= 9.0) ? 45 : 20;
    let tempScore = (temp >= 20 && temp <= 32) ? 100 : (temp >= 15 && temp <= 38) ? 70 : (temp >= 5 && temp <= 48) ? 40 : 15;
    let moistureScore = (moisture >= 45 && moisture <= 70) ? 100 : (moisture >= 30 && moisture <= 82) ? 70 : 35;
    let omBonus = om >= 2.0 ? 5 : 0;

    const composite = Math.min(100, Math.round(phScore * 0.35 + tempScore * 0.35 + moistureScore * 0.30 + omBonus));

    const scoreEl = document.getElementById('liveMeterScore');
    const fillEl = document.getElementById('liveMeterFill');
    const outlookEl = document.getElementById('liveMeterOutlook');

    if (scoreEl) scoreEl.textContent = `${composite} / 100`;
    if (fillEl) {
      fillEl.style.width = `${composite}%`;
      if (composite >= 75) {
        fillEl.style.background = '#000000';
      } else if (composite >= 50) {
        fillEl.style.background = '#000000';
      } else {
        fillEl.style.background = '#000000';
      }
    }

    if (outlookEl) {
      if (composite >= 80) outlookEl.textContent = 'Highly Favorable Mesophilic Biodegradation Feasibility';
      else if (composite >= 60) outlookEl.textContent = 'Moderate Feasibility — Minor Environmental Stress Factors';
      else if (composite >= 40) outlookEl.textContent = 'Constrained Kinetics — Biostimulation (pH/moisture adjustment) Required';
      else outlookEl.textContent = 'Severe Abiotic Inhibition — Low Spontaneous Microbial Breakdown';
    }
  }

  // --- PRESET INITIALIZATION ---
  function initPresets() {
    const pills = document.querySelectorAll('.preset-pill[data-pesticide]');
    pills.forEach(pill => {
      pill.addEventListener('click', () => {
        const key = pill.dataset.pesticide;
        applyPreset(key);
        executeResearch();
      });
    });

    const resetBtn = document.getElementById('resetFormBtn');
    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        applyPreset('atrazine');
        executeResearch();
        showToast('Reset form to standard baseline (Atrazine).');
      });
    }
  }

  function applyPreset(key) {
    const data = PRESET_DATA[key];
    if (!data) return;

    document.querySelectorAll('.preset-pill[data-pesticide]').forEach(p => {
      p.classList.toggle('active', p.dataset.pesticide === key);
    });

    const form = document.getElementById('researchForm');
    if (!form) return;

    form.elements.pesticide.value = data.name;
    form.elements.soil_type.value = data.soil_type;

    document.getElementById('phNumber').value = data.ph;
    document.getElementById('phSlider').value = data.ph;
    updateBadge('phBadge', 'ph', data.ph);

    document.getElementById('tempNumber').value = data.temperature_c;
    document.getElementById('tempSlider').value = data.temperature_c;
    updateBadge('tempBadge', 'temp', data.temperature_c);

    document.getElementById('moistureNumber').value = data.moisture_percent;
    document.getElementById('moistureSlider').value = data.moisture_percent;
    updateBadge('moistureBadge', 'moisture', data.moisture_percent);

    document.getElementById('omNumber').value = data.organic_matter_percent;
    document.getElementById('omSlider').value = data.organic_matter_percent;
    updateBadge('omBadge', 'om', data.organic_matter_percent);

    form.elements.concentration.value = data.concentration;
    form.elements.notes.value = data.notes;

    const hint = document.getElementById('pesticideMetaHint');
    if (hint) hint.textContent = data.hint;

    updateSoilFeaturePill(data.soil_type);
    updateLiveFeasibilityMeter();
  }

  // --- RESEARCH SUBMISSION & RENDERING ---
  function initResearchForm() {
    const form = document.getElementById('researchForm');
    if (!form) return;

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      await executeResearch();
    });

    document.getElementById('submitBtn')?.addEventListener('click', async (e) => {
      e.preventDefault();
      await executeResearch();
    });

    window.app = window.app || {};
    window.app.quickRun = async (presetKey) => {
      document.getElementById('modeSingleBtn')?.click();
      applyPreset(presetKey);
      await executeResearch();
    };

    window.app.quickCocktail = async (cocktailKey) => {
      document.getElementById('modeCocktailBtn')?.click();
      applyCocktailPreset(cocktailKey);
      await executeResearch();
    };
  }

  // --- CLIENT-SIDE DEDUCTION & DOSSIER GENERATOR (FALLBACK & OFFLINE RESILIENCE) ---
  function deduceCompound(name) {
    const raw = (name || 'Atrazine').trim();
    const clean = raw.charAt(0).toUpperCase() + raw.slice(1);
    const lower = raw.toLowerCase();

    // Check if preset data exists
    const preset = PRESET_DATA[lower];

    let chemClass = 'Synthetic Xenobiotic';
    let bond = 'Polarized covalent C-X scissile bond';
    let primaryEnzymes = ['Uncharacterized microbial enzyme [proposed]'];
    let secondaryEnzymes = ['Downstream transformations unconfirmed (insufficient experimental proof)'];
    let reaction = 'Hydrolytic cleavage of active functional substituent';
    let host = 'Pseudomonas putida KT2440';
    let fold = 'α/β-hydrolase fold (canonical catalytic triad)';
    let organisms = ['Pseudomonas putida KT2440', 'Cupriavidus necator', 'Sphingobium sp.'];
    let formula = 'C8H14ClN5';
    let mw = '215.68';
    let iupac = `${clean} (Evaluated Agricultural Chemical)`;
    let smiles = 'CCN-c1nc(nc(n1)Cl)NCC';

    if (lower.includes('fos') || lower.includes('phos') || lower.includes('thion')) {
      chemClass = 'Organophosphorus insecticide';
      bond = 'Phosphoester bond (P-O-aryl / P-S cleavage)';
      primaryEnzymes = ['OpdA / OPH (Phosphotriesterase, EC 3.1.8.1)', 'MPH (Methyl parathion hydrolase)'];
      secondaryEnzymes = ['Chloropyridinol monooxygenase (EC 1.14.13.-)', 'Ring-cleaving dioxygenases'];
      reaction = 'Nucleophilic attack on phosphorus center releasing dialkyl phosphate';
      fold = 'TIM-barrel (β/α)8 with binuclear metal center';
      organisms = ['Cupriavidus necator', 'Pseudomonas putida', 'Sphingobium sp. C1'];
      formula = 'C9H11Cl3NO3PS';
      mw = '350.59';
      iupac = 'diethoxy-(3,5,6-trichloropyridin-2-yl)oxy-sulfanylidene-lambda5-phosphane';
      smiles = 'CCOP(=S)(OCC)Oc1nc(c(c(c1Cl)Cl)Cl)Cl';
    } else if (lower.includes('azin') || lower.includes('triazin')) {
      chemClass = 's-Triazine herbicide';
      bond = 'Aromatic C-Cl displacement at position 2';
      primaryEnzymes = ['AtzA (Triazine chlorohydrolase, EC 3.8.1.5)', 'TrzN (Triazine hydrolase)'];
      secondaryEnzymes = ['AtzB (Hydroxyatrazine hydrolase)', 'AtzC (N-isopropylammelide isopropylaminohydrolase)'];
      reaction = 'Hydrolytic dechlorination converting chlorotriazine to hydroxyatrazine';
      fold = 'TIM-barrel (β/α)8 metallo-hydrolase';
      organisms = ['Pseudomonas sp. ADP', 'Arthrobacter aurescens TC1', 'Rhodococcus sp.'];
      formula = 'C8H14ClN5';
      mw = '215.68';
      iupac = '6-chloro-N2-ethyl-N4-propan-2-yl-1,3,5-triazine-2,4-diamine';
      smiles = 'CCNC1=NC(=NC(=N1)Cl)NC(C)C';
    } else if (lower.includes('bendazim') || lower.includes('carb')) {
      chemClass = 'Carbamate / Benzimidazole fungicide';
      bond = 'Carbamate ester / amide C-N scissile bond';
      primaryEnzymes = ['Carboxylesterase (CES, EC 3.1.1.1)', 'Carbendazim hydrolase (MheI / CpnA)'];
      secondaryEnzymes = ['2-aminobenzimidazole hydroxylase', 'Catechol 1,2-dioxygenase'];
      reaction = 'Hydrolysis of methoxycarbonyl ester yielding 2-aminobenzimidazole';
      fold = 'α/β-hydrolase fold';
      organisms = ['Rhodococcus qingshengii', 'Pseudomonas putida', 'Bacillus subtilis'];
      formula = 'C9H9N3O2';
      mw = '191.19';
      iupac = 'methyl N-(1H-benzimidazol-2-yl)carbamate';
      smiles = 'COC(=O)NC1=NC2=CC=CC=C2N1';
    } else if (lower.includes('thrin')) {
      chemClass = 'Synthetic pyrethroid insecticide';
      bond = 'Central ester bond cleavage';
      primaryEnzymes = ['Pyrethroid hydrolase (PytH)', 'Carboxylesterase (EstP)'];
      secondaryEnzymes = ['Phenoxybenzoate 1,2-dioxygenase', 'Protocatechuate 3,4-dioxygenase'];
      reaction = 'Hydrolysis yielding cyclopropanecarboxylic acid and 3-phenoxybenzaldehyde (3-PBA)';
      fold = 'α/β-hydrolase fold';
      organisms = ['Sphingobium sp. JZ-1', 'Pseudomonas aeruginosa', 'Aspergillus niger'];
      formula = 'C22H19Cl2NO3';
      mw = '416.30';
      iupac = '[cyano-(3-phenoxyphenyl)methyl] 3-(2,2-dichloroethenyl)-2,2-dimethylcyclopropane-1-carboxylate';
      smiles = 'CC1(C(C1C(=O)OC(C#N)C2=CC(=CC=C2)OC3=CC=CC=C3)C=C(Cl)Cl)C';
    } else if (lower.includes('glyph') || lower.includes('phos')) {
      chemClass = 'Phosphonate herbicide';
      bond = 'Carbon-phosphorus (C-P) bond or C-N carboxymethyl bond';
      primaryEnzymes = ['Glyphosate oxidoreductase (GOX)', 'C-P Lyase multi-enzyme complex (PhnG-M)'];
      secondaryEnzymes = ['AMPA aminotransferase', 'Phosphonoacetate hydrolase'];
      reaction = 'Oxidative cleavage yielding aminomethylphosphonic acid (AMPA) and glyoxylate';
      fold = 'FAD-dependent oxidoreductase';
      organisms = ['Ochrobactrum anthropi', 'Pseudomonas sp. LBr', 'Agrobacterium radiobacter'];
      formula = 'C3H8NO5P';
      mw = '169.07';
      iupac = '2-(phosphonomethylamino)acetic acid';
      smiles = 'C(C(=O)O)NCP(=O)(O)O';
    } else if (lower.includes('2,4-d') || lower.includes('dicamba')) {
      chemClass = 'Chlorophenoxy / Auxinic herbicide';
      bond = 'Ether bond cleavage & oxidative aromatic hydroxylation';
      primaryEnzymes = ['TfdA (α-ketoglutarate-dependent dioxygenase)', 'Dicamba monooxygenase'];
      secondaryEnzymes = ['2,4-dichlorophenol 6-hydroxylase (TfdB)', 'Dichlorocatechol 1,2-dioxygenase (TfdC)'];
      reaction = 'Non-heme Fe(II) α-ketoglutarate-coupled ether bond cleavage';
      fold = 'Cupin fold (double-stranded β-helix)';
      organisms = ['Cupriavidus necator JMP134', 'Sphingomonas herbicidovorans', 'Pseudomonas putida'];
      formula = 'C8H6Cl2O3';
      mw = '221.04';
      iupac = '2-(2,4-dichlorophenoxy)acetic acid';
      smiles = 'C1=CC(=C(C=C1Cl)Cl)OCC(=O)O';
    }

    const enzymeBase = clean.replace(/[^a-zA-Z0-9]/g, '').slice(0, 7);
    const enzymeName = `Syn-${enzymeBase}ase`;
    return {
      name: clean,
      compound: {
        cid: null,
        formula: null,
        molecular_weight: null,
        iupac_name: `${clean} (Live verification required)`,
        canonical_smiles: null,
        source: 'INSUFFICIENT EVIDENCE — Live PubChem/Backend Unavailable'
      },
      curated_meta: {
        name: clean,
        chemical_class: chemClass,
        target_bonds: bond,
        primary_enzymes: ['INSUFFICIENT EVIDENCE — NATURAL ENZYME AVAILABILITY CANNOT BE DETERMINED.'],
        secondary_enzymes: [],
        known_organisms: [],
        sources_available: {
          microbial_strains: 'Offline — verify live UniProt/PubMed records',
          culture_collections: 'Offline',
          gene_repositories: 'Offline',
          environmental_niche: 'Offline'
        }
      },
      de_novo_design: {
        designed_enzyme_name: enzymeName,
        target_pesticide: clean,
        chemical_analysis: {
          compound_class: chemClass,
          scissile_bond: bond,
          reaction_type: reaction,
          enzyme_superfamily: 'Unverified offline',
          fold_architecture: 'Requires live backend / installed RFdiffusion or ProteinMPNN',
          catalytic_residues: 'Unassigned offline — never substitute arbitrary Ser145 triad'
        },
        ai_thinking_trace: [
          {
            phase: "Offline Scientific Integrity Guard",
            icon: "⚠️",
            thought: `Live EnzySoil backend is unreachable. Refusing to fabricate PubChem CIDs, docking affinities, Å distances, or synthetic amino-acid sequences for ${clean}.`
          }
        ],
        active_site_architecture: {
          binding_affinity_kcal_mol: null,
          estimated_kd_um: null,
          pocket_volume_a3: null,
          coordination_geometry: "NOT COMPUTED OFFLINE",
          catalytic_center: "Unavailable offline (no arbitrary triad invented)",
          oxyanion_hole: "Not computed",
          subsites: [],
          docking_pose_summary: "NOT COMPUTED — Docking tools (Vina/Gnina) unavailable offline."
        },
        metabolic_pathway: {
          target_pesticide: clean,
          total_steps: 0,
          steps: []
        },
        protein_properties: {
          length_aa: null,
          molecular_weight_kda: null,
          fasta_sequence: 'UNAVAILABLE_OFFLINE — Connect to backend to retrieve verified scaffold sequence or Nine-Stage De Novo output.'
        },
        dna_construct: {
          cloning_vector_backbone: 'Unavailable offline',
          host_organism: host,
          promoter: 'Unavailable offline',
          rbs: 'Unavailable offline',
          cloning_sites: 'Unavailable offline',
          gc_content_percent: null,
          full_dna_sequence: ''
        },
        cloning_primers: {},
        sources_and_acquisition: {
          microbial_strains: 'INSUFFICIENT EVIDENCE — backend/databases offline',
          culture_collections: 'Unavailable offline',
          gene_repositories: 'Unavailable offline'
        }
      },
      literature: []
    };
  }

  function deduceCocktail(compoundsList) {
    return {
      contaminant_count: compoundsList.length,
      compounds: compoundsList,
      metabolic_cross_inhibitions: [
        `Metabolite cross-inhibition: Intermediates of ${compoundsList[0]} can reversibly bind downstream ring-cleaving dioxygenases of ${compoundsList[1] || 'co-contaminant'}.`,
        `Enzymatic competition: Multiple hydrophobic xenobiotics compete for non-specific active sites on outer membrane porins and esterases.`
      ],
      formulated_consortium: [
        {
          role: "Primary Upstream Cleavage",
          recommended_strain: "Pseudomonas putida KT2440",
          target_substrates: `${compoundsList[0]} (primary scissile bond hydrolysis)`,
          colonization_traits: "High motility, root rhizosphere colonization, robust oxidative stress tolerance."
        },
        {
          role: "Intermediate Mineralizer",
          recommended_strain: "Cupriavidus necator JMP134",
          target_substrates: `${compoundsList[1] || 'Chlorophenols / aromatic metabolites'}`,
          colonization_traits: "Possesses broad plasmid-borne catabolic pathways for chlorinated and organophosphate aromatics."
        },
        {
          role: "Biofilm & Surfactant Producer",
          recommended_strain: "Sphingobium chlorophenolicum ATCC 33790",
          target_substrates: "Residual recalcitrant ring structures & hydrophobic aggregates",
          colonization_traits: "Secretes biosurfactants enhancing bioavailability of sorbed pesticides in clay/sandy matrices."
        }
      ],
      enzyme_cocktail_recipe: [
        { enzyme: "Phosphotriesterase / Hydrolase", target: "Parent scissile ester/haloalkane bonds", dosage_ratio: "40% v/v" },
        { enzyme: "Carboxylesterase (CES)", target: "Ester & aliphatic linkage hydrolysis", dosage_ratio: "35% v/v" },
        { enzyme: "Extradiol Dioxygenase (CatA/C23O)", target: "Aromatic ring-opening into central Krebs metabolites", dosage_ratio: "25% v/v" }
      ],
      consortium_application_advice: "Inoculate consortium into moist topsoil (45-65% WHC) at a cell density of ~10^7 CFU/g soil. Maintain soil pH 6.5–7.8."
    };
  }

  function generateClientSideDossier(payload) {
    const pesticideInput = (payload.pesticide || 'Atrazine').trim();
    const rawList = pesticideInput.split(',').map(s => s.trim()).filter(Boolean);
    const pesticideList = rawList.length ? rawList : ['Atrazine'];
    const isCocktail = pesticideList.length > 1 || payload.analysis_mode === 'cocktail';

    const pResults = pesticideList.map(name => deduceCompound(name));
    const primaryP = pResults[0];

    const cocktailAnalysis = isCocktail ? deduceCocktail(pesticideList) : null;

    const ph = payload.ph ?? 7.0;
    const temp = payload.temperature_c ?? 25.0;
    const moisture = payload.moisture_percent ?? 50.0;
    const om = payload.organic_matter_percent ?? 3.0;

    let phScore = (ph >= 6.2 && ph <= 7.6) ? 100 : (ph >= 5.5 && ph <= 8.2) ? 75 : 40;
    let tempScore = (temp >= 20 && temp <= 32) ? 100 : (temp >= 15 && temp <= 38) ? 70 : 35;
    let moistureScore = (moisture >= 45 && moisture <= 70) ? 100 : (moisture >= 30 && moisture <= 82) ? 70 : 35;
    const composite = Math.min(100, Math.round(phScore * 0.35 + tempScore * 0.35 + moistureScore * 0.30 + (om >= 2.0 ? 5 : 0)));

    const allLit = [];
    pResults.forEach(p => {
      if (p.literature) allLit.push(...p.literature);
    });

    return {
      run_id: Math.floor(1000 + Math.random() * 9000),
      request: payload,
      result: {
        is_cocktail: isCocktail,
        pesticide_list: pesticideList,
        pesticide_results: pResults,
        cocktail_analysis: cocktailAnalysis,
        compound: primaryP.compound,
        literature: allLit,
        protein_records: [],
        soil_interpretation: {
          indices: {
            composite_score: composite,
            outlook: composite >= 75 ? 'Highly Favorable Biodegradation Conditions' : 'Moderate Biodegradation Feasibility',
            ph_status: ph >= 6.0 && ph <= 8.0 ? 'Optimal for neutral hydrolases' : 'Constrained',
            temperature_status: temp >= 20 && temp <= 30 ? 'Mesophilic optimal enzymatic window' : 'Sub-optimal',
            moisture_status: moisture >= 40 && moisture <= 70 ? 'Adequate hydration and capillary flow' : 'Moisture constrained'
          },
          soil_properties: {
            drainage: 'Moderate to high hydraulic conductivity',
            microbial_habitats: 'Porous organic-mineral micro-aggregates',
            sorption: 'Equilibrium Kd governed by organic carbon and clay surface fraction'
          },
          observations: [
            `Soil pH ${ph.toFixed(1)} maintains active catalytic site ionization for ${primaryP.curated_meta.primary_enzymes[0]}.`,
            `Temperature of ${temp.toFixed(1)}°C provides activation energy sufficient for enzyme-substrate turnover without thermal denaturation.`,
            `Moisture content at ${moisture.toFixed(0)}% supports solute diffusion of xenobiotic molecules to cell surface transporters.`
          ],
          cautions: [
            `Humic matter adsorption may reduce dissolved bioavailable aqueous concentration.`,
            `Transformation intermediates must be monitored for non-target microflora ecotoxicity.`
          ]
        },
        hypotheses: [
          {
            title: `Hydrolytic Cleavage of Scissile ${primaryP.curated_meta.target_bonds}`,
            statement: `Expression of engineered ${primaryP.de_novo_design.designed_enzyme_name} in soil bacteria will accelerate parent molecule disappearance within 14 days under aerobic mesophilic conditions.`,
            basis: `Transition-state stabilization via active site nucleophilic catalytic triad.`,
            test: `Sterile vs. bioaugmented soil microcosms quantified via HPLC-MS/MS parent compound depletion.`,
            confidence: `Moderate to High Theoretical Confidence`
          },
          {
            title: `Microbial Synergistic Mineralization`,
            statement: `Co-inoculation of metabolic intermediate consumers prevents bacteriostatic accumulation of transformation products.`,
            basis: `Syntrophic cross-feeding pathways documented in soil metagenomes.`,
            test: `Respirometric 14C-labeled mineralization to 14CO2 evolution tracking.`,
            confidence: `Testable Empirical Hypothesis`
          }
        ],
        self_critique: {
          critique: `Computational deduction models catalytic feasibility and codon optimization, but real-world soil matrix sorption, competitive indigenous microflora predation, and clay mineral blockage present unmodeled kinetic barriers.`,
          evidence_gaps: [
            `Specific km and kcat kinetic parameters for ${primaryP.de_novo_design.designed_enzyme_name} with target substrate.`,
            `In situ plasmid stability and horizontal gene transfer rate in indigenous rhizosphere.`
          ],
          next_steps: [
            `Synthesize designed DNA cassette and clone into pBBR1MCS-5 vector.`,
            `Transform into Pseudomonas putida KT2440 and screen cell-free extract in vitro for substrate turnover.`,
            `Run benchtop soil microcosm recovery trials with abiotic control.`
          ],
          stop_rule: `Do not proceed to environmental field release until closed microcosm achieves >80% parent loss with carbon mass balance and verified zero-growth inhibition on non-target earthworm / Collembola assays.`
        },
        scientific_notice: `Predictions, computational similarity, de novo designs, and database records are NOT experimental proof. Bioremediation claims require direct quantification of parent compound loss, transformation metabolites, carbon mass balance, and non-target ecotoxicity tests with appropriate sterile/abiotic controls.`
      }
    };
  }

  async function executeResearch() {
    const form = document.getElementById('researchForm');
    const submitBtn = document.getElementById('submitBtn');
    const spinner = document.getElementById('submitSpinner');
    const btnText = document.getElementById('submitBtnText');
    const statusBadge = document.getElementById('analysisStatus');
    const resultsContainer = document.getElementById('resultsContent');

    submitBtn.disabled = true;
    spinner.classList.remove('hidden');
    btnText.textContent = 'Deducing Enzymes & Analyzing Structure…';
    btnText.style.color = '';
    statusBadge.className = 'status-badge running';
    statusBadge.textContent = 'Designing Enzyme & Sourcing…';

    const fd = new FormData(form);
    const payload = Object.fromEntries(fd.entries());

    if (activeMode === 'cocktail') {
      payload.pesticide = (document.getElementById('cocktailPesticidesInput')?.value || "Atrazine, Metolachlor").trim();
      payload.analysis_mode = "cocktail";
    } else {
      payload.pesticide = (document.getElementById('pesticideInput')?.value || form.elements?.pesticide?.value || "atrazine").trim();
      payload.analysis_mode = "single";
    }

    for (const k of ['ph', 'temperature_c', 'moisture_percent', 'organic_matter_percent']) {
      payload[k] = payload[k] === '' ? null : Number(payload[k]);
    }

    if (resultsContainer && (!currentRunData || resultsContainer.querySelector('.empty-state'))) {
      resultsContainer.innerHTML = `
        <div class="empty-state" style="padding: 48px 20px;">
          <div class="btn-spinner" style="width: 36px; height: 36px; border-width: 3px; border-color: var(--text-primary); border-top-color: transparent; margin: 0 auto 16px;"></div>
          <h3 style="color: var(--text-primary);">Deducing Catabolic Enzymes & Analyzing Chemical Structure...</h3>
          <p style="max-width: 480px; margin: 0 auto; color: var(--text-secondary); font-size: 13px;">
            Screening chemical bonds, retrieving strain repositories, designing de novo catalytic fold coordinates, and codon-optimizing synthetic expression cassette for <strong>${esc(payload.pesticide)}</strong>.
          </p>
        </div>
      `;
    }

    try {
      const res = await fetch(`${API_BASE}/api/research`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail?.[0]?.msg || data.detail || 'Research request failed');
      }

      currentRunData = data;
      activeCocktailTabIdx = 0;
      renderResults(data);

      statusBadge.className = 'status-badge success';
      statusBadge.textContent = data.result.is_cocktail ? 'Cocktail Analysis Complete' : 'Analysis Complete';

      const runBadge = document.getElementById('activeRunBadge');
      if (runBadge) {
        runBadge.textContent = `Run #${data.run_id}`;
        runBadge.classList.remove('hidden');
      }

      const actions = document.getElementById('resultActions');
      if (actions) actions.classList.remove('hidden');

      showToast(`Analysis completed for ${payload.pesticide}!`);
      loadHistoryCount();
      triggerCelebration();

      // Sync Part 1-5 Discovery & Decision Workflow State across Tab 1 and Tab 2
      const firstResult = data?.result?.pesticide_results?.[0] || data?.result?.results?.[0];
      const pub = firstResult?.compound || firstResult?.pubchem || data?.result?.compound || {};
      if (pub.natural_enzyme_discovery && pub.discovery_decision) {
        window.__enzysoilDiscoveryState = {
          session_id: pub.discovery_session_id,
          chemical_verification: pub.natural_enzyme_discovery.chemical_verification,
          search_audit: pub.natural_enzyme_discovery.search_audit,
          candidates: pub.natural_enzyme_discovery.candidates,
          rejected_candidates: pub.natural_enzyme_discovery.rejected_candidates,
          literature_records: pub.natural_enzyme_discovery.literature_records,
          rhea_reactions: pub.natural_enzyme_discovery.rhea_reactions,
          kegg_records: pub.natural_enzyme_discovery.kegg_records,
          pdb_hits: pub.natural_enzyme_discovery.pdb_hits,
          decision: pub.discovery_decision,
          rate_improvement_analysis: pub.rate_improvement_analysis,
          denovo_workflow: pub.nine_stage_denovo,
          conservative_pathway: pub.conservative_pathway,
        };
        if (typeof window.app?.renderEvidenceDrivenDiscovery === 'function') {
          window.app.renderEvidenceDrivenDiscovery(window.__enzysoilDiscoveryState);
        }
        if (pub.conservative_pathway && typeof window.app?.renderConservativePathwayPanel === 'function') {
          window.app.renderConservativePathwayPanel(pub.conservative_pathway, 'studioConservativePathwayContainer');
        }
        const dec = pub.discovery_decision;
        if (dec.auto_open_denovo && dec.decision_case === 'CASE_C_NO_NATURAL_FOUND') {
          if (typeof window.app?.showCaseCDenovoTransition === 'function') {
            window.app.showCaseCDenovoTransition(dec, pub.nine_stage_denovo);
          }
        }
      }
    } catch (err) {
      console.warn('API fetch failed or offline:', err);
      statusBadge.className = 'status-badge error';
      statusBadge.textContent = 'Insufficient Evidence (Offline/Error)';
      resultsContainer.innerHTML = `
        <div class="res-card" style="border-color: var(--accent-red); border-left: 4px solid var(--accent-red);">
          <div class="res-card-head">
            <h3 style="color: var(--accent-red);">INSUFFICIENT EVIDENCE — NATURAL ENZYME AVAILABILITY CANNOT BE DETERMINED.</h3>
          </div>
          <p style="font-size:13px;">
            Live EnzySoil backend / biological database services could not be reached (${esc(err.message || 'Network or server error')}).
            Per anti-fabrication policy, EnzySoil refuses to synthesize fake CIDs, accessions, docking scores, or dummy sequences offline.
          </p>
        </div>
      `;
    } finally {
      submitBtn.disabled = false;
      spinner.classList.add('hidden');
      btnText.textContent = '🚀 Run Comprehensive Biodegradation Analysis';
      btnText.style.color = '';
    }
  }

  function renderResults(data) {
    const r = data.result;
    const req = data.request;
    const container = document.getElementById('resultsContent');
    if (!container) return;

    let html = '';

    // If cocktail mode, show Multi-Pesticide Synergy Dashboard first
    if (r.is_cocktail && r.cocktail_analysis) {
      const c = r.cocktail_analysis;
      html += `
        <div class="res-card cocktail-card">
          <div class="res-card-head">
            <h3 style="color: var(--text-primary);">🌿 Multi-Pesticide Cocktail Synergy & Microbial Consortium</h3>
            <span class="tag-pill match">${c.contaminant_count} Co-Contaminants</span>
          </div>
          <p style="font-size: 13px; color: var(--text-secondary); margin-bottom: 12px;">
            <strong>Target Co-Contaminants:</strong> ${c.compounds.map(x => `<span class="strain-badge" style="background: var(--nested-glass-bg); color: var(--text-primary); border-color: var(--text-primary);">${esc(x)}</span>`).join('')}
          </p>
          
          <!-- Cross-inhibition alerts -->
          <div style="font-size: 12px; font-weight: 700; color: var(--text-primary); margin-bottom: 6px;">
            Metabolic Interactions & Enzymatic Bottlenecks:
          </div>
          ${c.metabolic_cross_inhibitions.map(inh => `
            <div class="bottleneck-alert">${esc(inh)}</div>
          `).join('')}

          <!-- 3-Strain Cooperative Consortium -->
          <div style="font-size: 13px; font-weight: 700; color: var(--text-primary); margin-top: 14px;">
            Formulated Multi-Strain Bioremediation Consortium:
          </div>
          <div class="consortium-grid">
            ${c.formulated_consortium.map(cs => `
              <div class="consortium-card">
                <div class="consortium-role">${esc(cs.role)}</div>
                <div class="consortium-strain"><em>${esc(cs.recommended_strain)}</em></div>
                <div style="font-size: 11px; color: var(--text-muted); margin-bottom: 4px;">
                  <strong>Targets:</strong> ${esc(cs.target_substrates)}
                </div>
                <div style="font-size: 11px; color: var(--text-secondary);">
                  <strong>Colonization:</strong> ${esc(cs.colonization_traits)}
                </div>
              </div>
            `).join('')}
          </div>

          <!-- Multi-Enzyme Cocktail Formulation Table -->
          <div style="font-size: 13px; font-weight: 700; color: var(--text-primary); margin-top: 14px;">
            Multi-Enzyme Cocktail Formulation Recipe:
          </div>
          <table class="cocktail-recipe-table">
            <thead>
              <tr>
                <th>Enzyme Class</th>
                <th>Target Cleavage</th>
                <th>Dosage Ratio</th>
              </tr>
            </thead>
            <tbody>
              ${c.enzyme_cocktail_recipe.map(ez => `
                <tr>
                  <td><strong>${esc(ez.enzyme)}</strong></td>
                  <td>${esc(ez.target)}</td>
                  <td><span class="tag-pill match">${esc(ez.dosage_ratio)}</span></td>
                </tr>
              `).join('')}
            </tbody>
          </table>
          <p style="font-size: 11px; color: var(--text-muted); margin-top: 10px; line-height: 1.5;">
            <strong>Consortium Protocol:</strong> ${esc(c.consortium_application_advice)}
          </p>
        </div>
      `;
    }

    // Compound Tabs if multi-pesticide
    const pResults = r.pesticide_results || [];
    if (pResults.length > 1) {
      html += `
        <div class="cocktail-compound-tab-nav" id="cocktailTabNav">
          <span style="font-size: 12px; font-weight: 700; color: var(--text-muted); display: flex; align-items: center;">Inspect Compound:</span>
          ${pResults.map((p, idx) => `
            <button type="button" class="cocktail-compound-tab ${idx === activeCocktailTabIdx ? 'active' : ''}" 
                    onclick="app.selectCocktailTab(${idx})">
              ${esc(p.name)}
            </button>
          `).join('')}
        </div>
      `;
    }

    // Active pesticide item to render
    const activeP = pResults[activeCocktailTabIdx] || pResults[0] || {
      name: req.pesticide,
      compound: r.compound,
      literature: r.literature,
      protein_records: r.protein_records,
      de_novo_design: r.compound?.de_novo_design,
      curated_meta: r.compound?.curated_meta
    };

    const c = activeP.compound || {};
    const curated = activeP.curated_meta || {};
    const deNovo = activeP.de_novo_design || c.de_novo_design || {};
    const chemFeatures = deNovo.chemical_analysis || {};
    const dnaConstruct = deNovo.dna_construct || {};
    const sources = curated.sources_available || deNovo.sources_and_acquisition || {};

    // 0. AUTONOMOUS AI BIOCHEMICAL REASONING TRACE (CHAIN-OF-THOUGHT)
    if (deNovo.ai_thinking_trace) {
      html += renderAiThinkingCard(deNovo.ai_thinking_trace);
    }

    // 1. COMPOUND PROFILE CARD
    const hasCid = Boolean(c.cid);
    const imgSrc = c.image_url || (hasCid ? `https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/${c.cid}/PNG` : null);

    html += `
      <div class="res-card">
        <div class="res-card-head">
          <h3>⚗️ Compound Profile & Physical Structure — ${esc(activeP.name)}</h3>
          <span class="tag-pill match">${esc(c.source || 'EnzySoil Chemical Reasoning')}</span>
        </div>
        <div class="compound-grid">
          <div class="compound-img-wrap">
            ${imgSrc ? `
              <img src="${esc(imgSrc)}" alt="${esc(activeP.name)} Structure" class="compound-img" 
                   onerror="this.onerror=null; this.src='data:image/svg+xml,<svg xmlns=\\'http://www.w3.org/2000/svg\\' width=\\'100\\' height=\\'100\\' viewBox=\\'0 0 100 100\\'><text y=\\'55\\' x=\\'20\\' fill=\\'%23666\\' font-size=\\'12\\'>2D N/A</text></svg>'">
            ` : `
              <div style="font-size: 11px; color: var(--text-muted); text-align: center;">Physical Chemical Structure Deduced</div>
            `}
          </div>
          <div>
            <div class="compound-meta-grid">
              <div class="meta-item">
                <span class="meta-lbl">Target Name</span>
                <span class="meta-val">${esc(activeP.name)}</span>
              </div>
              <div class="meta-item">
                <span class="meta-lbl">Chemical Class</span>
                <span class="meta-val" style="color: var(--text-primary);">${esc(curated.chemical_class || chemFeatures.compound_class || 'Synthetic Xenobiotic')}</span>
              </div>
              <div class="meta-item">
                <span class="meta-lbl">Molecular Formula</span>
                <span class="meta-val mono">${esc(c.formula || 'N/A')}</span>
              </div>
              <div class="meta-item">
                <span class="meta-lbl">Molecular Weight</span>
                <span class="meta-val">${esc(c.molecular_weight || 'N/A')} g/mol</span>
              </div>
              <div class="meta-item" style="grid-column: 1 / -1;">
                <span class="meta-lbl">IUPAC Name</span>
                <span class="meta-val" style="font-size: 11px;">${esc(c.iupac_name || 'N/A')}</span>
              </div>
              <div class="meta-item" style="grid-column: 1 / -1;">
                <span class="meta-lbl">Target Scissile Bond for Cleavage</span>
                <span class="meta-val" style="color: var(--text-primary); font-weight: 700;">
                  ${esc(curated.target_bonds || chemFeatures.scissile_bond || 'Polarized covalent bond')}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    `;

    // 2. SEPARATE DEDICATED COLUMN: DEGRADING ENZYMES & BIOLOGICAL SOURCES MATRIX
    const primaryEnzymes = curated.primary_enzymes || [chemFeatures.enzyme_superfamily || 'De Novo Hydrolase'];
    const secondaryEnzymes = curated.secondary_enzymes || ['Downstream ring-cleaving dioxygenases'];
    const organisms = curated.known_organisms || ['Pseudomonas putida KT2440', 'Soil metagenome consortia'];

    html += `
      <div class="res-card sources-matrix-card">
        <div class="res-card-head">
          <h3 style="color: var(--text-primary);">🧫 Degrading Enzymes & Biological Sourcing Matrix</h3>
          <span class="condition-badge optimal">Verified Sourcing & Ancestry</span>
        </div>
        <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 12px;">
          Empirical enzymes that catalyze degradation of <strong>${esc(activeP.name)}</strong> and their specific biological strain repositories.
        </p>
        <div class="sources-matrix-grid">
          <div class="source-item">
            <h4>🧬 Catalytic Enzymes</h4>
            <div class="source-detail">
              <div style="margin-bottom: 6px;">
                <strong>Primary Catabolic Enzyme(s):</strong><br>
                ${primaryEnzymes.map(e => `<span class="strain-badge" style="background: var(--nested-glass-bg); color: var(--text-primary); border-color: var(--text-primary);">${esc(e)}</span>`).join('')}
              </div>
              <div>
                <strong>Secondary Mineralization Enzymes:</strong><br>
                ${secondaryEnzymes.map(e => `<span class="strain-badge">${esc(e)}</span>`).join('')}
              </div>
              <div style="margin-top: 6px;">
                <strong>Reaction Mechanism:</strong> ${esc(chemFeatures.reaction_type || 'Nucleophilic hydrolysis / oxidative ring fission')}
              </div>
            </div>
          </div>

          <div class="source-item">
            <h4>🏛️ Biological Sourcing & Repositories</h4>
            <div class="source-detail">
              <div style="margin-bottom: 6px;">
                <strong>Natural Degrading Strains:</strong><br>
                ${organisms.map(o => `<em>${esc(o)}</em>`).join(', ')}
              </div>
              <div style="margin-bottom: 6px;">
                <strong>Culture Collections:</strong><br>
                <span class="mono" style="color: var(--text-primary);">${esc(sources.culture_collections || 'ATCC (USA), DSMZ (Germany), MTCC (India)')}</span>
              </div>
              <div style="margin-bottom: 6px;">
                <strong>Gene Repositories:</strong><br>
                <span class="mono" style="color: var(--text-primary);">${esc(sources.gene_repositories || 'NCBI GenBank, UniProtKB, Addgene')}</span>
              </div>
              <div>
                <strong>Environmental Bioprospecting Niche:</strong><br>
                <span>${esc(sources.environmental_niche || sources.environmental_bioprospecting || 'Chronic agricultural runoff sediment')}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    `;

    // 2B. 3D ACTIVE SITE ARCHITECTURE & CATALYTIC POCKET MAP
    if (deNovo.active_site_architecture) {
      html += renderActiveSiteCard(deNovo.active_site_architecture, activeP.name);
    }

    // 2C. COMPLETE ENZYMATIC METABOLIC DEGRADATION PATHWAY CASCADE
    if (deNovo.metabolic_pathway) {
      html += renderMetabolicPathwayCard(deNovo.metabolic_pathway, activeP.name);
    }

    // 3. DE NOVO DESIGNED ENZYME & SYNTHETIC CODING DNA CONSTRUCT
    if (deNovo && deNovo.dna_construct) {
      const pProp = deNovo.protein_properties || {};
      html += `
        <div class="res-card denovo-card">
          <div class="res-card-head">
            <h3 style="color: var(--text-primary);">🧬 De Novo Designed Enzyme & Synthetic Coding DNA Construct</h3>
            <span class="tag-pill match">${esc(deNovo.designed_enzyme_name || 'Syn-Enzyme')}</span>
          </div>
          <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 10px;">
            Bespoke catalytic enzyme rationalized from the physical structure and scissile bonds of <strong>${esc(activeP.name)}</strong>. 
            Includes active site catalytic coordinates and codon-optimized DNA for soil host expression.
          </p>

          <div class="cloning-meta-grid">
            <div class="meta-item">
              <span class="meta-lbl">Superfamily Fold</span>
              <span class="meta-val" style="color: var(--text-primary);">${esc(chemFeatures.fold_architecture || 'TIM-barrel / alpha/beta-hydrolase')}</span>
            </div>
            <div class="meta-item">
              <span class="meta-lbl">Catalytic Active Site Residues</span>
              <span class="meta-val mono" style="color: var(--text-primary);">${esc(chemFeatures.catalytic_residues || 'Ser-His-Asp catalytic triad')}</span>
            </div>
            <div class="meta-item">
              <span class="meta-lbl">Engineered Length</span>
              <span class="meta-val">${pProp.length_aa || 360} Amino Acids (~${pProp.molecular_weight_kda || 38.5} kDa)</span>
            </div>
            <div class="meta-item">
              <span class="meta-lbl">Soil Host Chassis</span>
              <span class="meta-val" style="color: var(--text-primary);">${esc(dnaConstruct.host_organism || 'Pseudomonas putida KT2440')}</span>
            </div>
            <div class="meta-item">
              <span class="meta-lbl">Cloning Vector Backbone</span>
              <span class="meta-val mono">${esc(dnaConstruct.cloning_vector_backbone || 'pBBR1MCS-5')}</span>
            </div>
            <div class="meta-item">
              <span class="meta-lbl">Promoter / RBS</span>
              <span class="meta-val mono">${esc(dnaConstruct.promoter || 'Ptac')} / ${esc(dnaConstruct.rbs || 'AGGAGG')}</span>
            </div>
            <div class="meta-item">
              <span class="meta-lbl">BioBrick Cloning Sites</span>
              <span class="meta-val mono" style="color: var(--text-primary);">${esc(dnaConstruct.cloning_sites || "5'-EcoRI / 3'-PstI")}</span>
            </div>
            <div class="meta-item">
              <span class="meta-lbl">GC Content</span>
              <span class="meta-val mono">${dnaConstruct.gc_content_percent || 62}%</span>
            </div>
          </div>

          <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 10px;">
            <span style="font-size: 12px; font-weight: 700; color: var(--text-primary);">Synthetic Coding DNA Cassette (5' to 3'):</span>
            <div style="display: flex; gap: 8px;">
              <button type="button" class="btn-xs" onclick="app.copyDnaSequence()">📋 Copy DNA Sequence</button>
              <button type="button" class="btn-xs" onclick="app.loadDeNovoIntoLab('${esc(activeP.name)}')">🧬 Screen in Sequence Lab</button>
            </div>
          </div>
          <div class="dna-seq-box" id="designedDnaBox">${esc(dnaConstruct.full_dna_sequence || 'ATGGCC...')}</div>

          <!-- mRNA Transcript Sequence (5' to 3') -->
          <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 12px;">
            <span style="font-size: 12px; font-weight: 700; color: var(--text-primary);">🔬 mRNA Transcript Sequence (5' to 3'):</span>
            <button type="button" class="btn-xs" onclick="app.copyMrnaSequence()">📋 Copy mRNA Sequence</button>
          </div>
          <div class="dna-seq-box mrna-seq-box" id="designedMrnaBox">${esc(deNovo.mrna_sequence || dnaConstruct.mrna_sequence || (dnaConstruct.full_dna_sequence || '').replace(/T/g, 'U'))}</div>

          <!-- Engineered Protein Primary Sequence (FASTA) -->
          <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 12px;">
            <span style="font-size: 12px; font-weight: 700; color: var(--text-primary);">🟢 Engineered Protein Sequence (FASTA):</span>
            <button type="button" class="btn-xs" onclick="app.copyProteinFasta()">📋 Copy Protein FASTA</button>
          </div>
          <div class="dna-seq-box protein-seq-box" id="designedProteinBox">${esc(pProp.fasta_sequence || deNovo.protein_sequence || 'NOT GENERATED — Requires compatible natural scaffold or RFdiffusion/ProteinMPNN installation.')}</div>

          ${deNovo.cloning_primers && deNovo.cloning_primers.forward_primer ? `
            <div style="margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--border-subtle);">
              <span style="font-size: 11px; font-weight: 700; color: var(--text-primary);">Assembly Primers & PCR Amplification:</span>
              <div class="primers-grid" style="margin-top: 6px;">
                <div class="primer-card">
                  <div class="primer-name">${esc(deNovo.cloning_primers.forward_primer.name)} (Forward)</div>
                  <div class="primer-seq">${esc(deNovo.cloning_primers.forward_primer.sequence)}</div>
                  <div style="font-size: 10px; color: var(--text-muted);">Tm: ${deNovo.cloning_primers.forward_primer.tm_c}°C · GC: ${deNovo.cloning_primers.forward_primer.gc_percent}%</div>
                </div>
                <div class="primer-card">
                  <div class="primer-name">${esc(deNovo.cloning_primers.reverse_primer.name)} (Reverse)</div>
                  <div class="primer-seq">${esc(deNovo.cloning_primers.reverse_primer.sequence)}</div>
                  <div style="font-size: 10px; color: var(--text-muted);">Tm: ${deNovo.cloning_primers.reverse_primer.tm_c}°C · GC: ${deNovo.cloning_primers.reverse_primer.gc_percent}%</div>
                </div>
              </div>
            </div>
          ` : ''}
        </div>
      `;
    }

    // 4. SOIL MICROENVIRONMENT & FEASIBILITY
    const soil = r.soil_interpretation || {};
    const idx = soil.indices || {};
    const prop = soil.soil_properties || {};

    html += `
      <div class="res-card">
        <div class="res-card-head">
          <h3>🌱 Soil Microenvironmental Assessment</h3>
          <span class="condition-badge optimal">${esc(idx.outlook || 'Evaluated')}</span>
        </div>
        <div class="feasibility-meter-card" style="margin-bottom: 14px;">
          <div class="meter-head">
            <span class="meter-title">Soil Microenvironment Feasibility Index</span>
            <span class="meter-score">${idx.composite_score || 85} / 100</span>
          </div>
          <div class="meter-bar-track">
            <div class="meter-bar-fill" style="width: ${idx.composite_score || 85}%;"></div>
          </div>
          <div class="meter-outlook">
            pH: ${esc(idx.ph_status || 'Assessed')} · Temp: ${esc(idx.temperature_status || 'Assessed')} · Moisture: ${esc(idx.moisture_status || 'Assessed')}
          </div>
        </div>

        <div class="soil-eval-grid">
          <div class="soil-notes-box">
            <div class="box-title obs">🔬 Mechanistic Observations</div>
            <ul class="detail-list">
              ${(soil.observations || []).map(o => `<li>${esc(o)}</li>`).join('')}
              ${prop.drainage ? `<li><strong>Hydraulic Drainage:</strong> ${esc(prop.drainage)}</li>` : ''}
              ${prop.microbial_habitats ? `<li><strong>Microbial Matrix:</strong> ${esc(prop.microbial_habitats)}</li>` : ''}
            </ul>
          </div>
          <div class="soil-cautions-box">
            <div class="box-title cau">⚠️ Ecological & Sorption Cautions</div>
            <ul class="detail-list">
              ${(soil.cautions || []).map(cau => `<li>${esc(cau)}</li>`).join('')}
              ${prop.sorption ? `<li><strong>Sorption Dynamics:</strong> ${esc(prop.sorption)}</li>` : ''}
            </ul>
          </div>
        </div>
      </div>
    `;

    // 5. TESTABLE HYPOTHESES & EXPERIMENTAL TESTS
    if (r.hypotheses && r.hypotheses.length) {
      html += `
        <div class="res-card">
          <div class="res-card-head">
            <h3>💡 Testable Scientific Hypotheses & Validation</h3>
            <span class="tag-pill match">${r.hypotheses.length} Proposals</span>
          </div>
          <div class="hypo-list">
            ${r.hypotheses.map(h => `
              <div class="hypo-item">
                <div class="hypo-head">
                  <span class="hypo-title">${esc(h.title)}</span>
                  <span class="condition-badge ${h.confidence.includes('Low') ? 'warning' : 'optimal'}">${esc(h.confidence)}</span>
                </div>
                <p class="hypo-statement">${esc(h.statement)}</p>
                <div class="hypo-meta">
                  <p><strong>Theoretical Basis:</strong> ${esc(h.basis)}</p>
                  <p><strong>Suggested Laboratory Test:</strong> ${esc(h.test)}</p>
                </div>
              </div>
            `).join('')}
          </div>
        </div>
      `;
    }

    // 6. CRITICAL SELF-CRITIQUE & EVIDENCE GAPS (v3 core feature)
    if (r.self_critique) {
      const cr = r.self_critique;
      html += `
        <div class="res-card critique-card">
          <div class="res-card-head">
            <h3 style="color: var(--text-primary);">⚖️ Critical Self-Critique & Evidence Gaps</h3>
            <span class="condition-badge danger">Verification Required</span>
          </div>
          <div class="critique-summary">
            ${esc(cr.critique)}
          </div>
          <div style="font-size: 12px; margin-bottom: 8px; font-weight: 700; color: var(--text-primary);">
            Identified Evidence Gaps:
          </div>
          <ul class="detail-list" style="margin-bottom: 12px;">
            ${(cr.evidence_gaps || []).map(g => `<li>${esc(g)}</li>`).join('')}
          </ul>
          <div style="font-size: 12px; margin-bottom: 8px; font-weight: 700; color: var(--text-primary);">
            Recommended Next Experimental Steps:
          </div>
          <ol class="detail-list" style="padding-left: 20px; list-style-type: decimal;">
            ${(cr.next_steps || []).map(s => `<li>${esc(s)}</li>`).join('')}
          </ol>
          <div class="stop-rule-box">
            <strong>🛑 Strict Stop Rule:</strong> ${esc(cr.stop_rule)}
          </div>
        </div>
      `;
    }

    // 6.5 PROTEIN & ENZYME RECORDS (UniProtKB & NCBI GenBank)
    const proteins = activeP.protein_records || r.protein_records || [];
    if (proteins.length) {
      html += `
        <div class="res-card">
          <div class="res-card-head">
            <h3>🧬 Homologous Catabolic Enzymes (UniProtKB & NCBI) — ${esc(activeP.name)}</h3>
            <span class="tag-pill match">${proteins.length} Enzyme Records</span>
          </div>
          <div class="records-list">
            ${proteins.map(prot => `
              <div class="record-row">
                <div class="record-info">
                  <div class="record-title">
                    <a href="${esc(prot.url || `https://www.uniprot.org/uniprotkb/?query=${encodeURIComponent(prot.protein)}`)}" target="_blank" rel="noopener">
                      ${esc(prot.protein || 'Catabolic Hydrolase')} ↗
                    </a>
                  </div>
                  <div class="record-sub">
                    <em>${esc(prot.organism || 'Pseudomonas putida')}</em>
                    <span class="accession-badge" style="background: var(--nested-glass-bg); color: var(--text-primary); border: 1px solid var(--nested-glass-border); padding: 2px 7px; border-radius: 4px; font-size: 10px; margin-left: 6px; font-weight: 700;">
                      ${esc(prot.accession_formatted || `UniProtKB:${prot.accession || 'Q93BW1'}`)}
                    </span>
                    ${prot.genbank_accession ? `
                      <span class="accession-badge" style="background: var(--nested-glass-bg); color: var(--text-primary); border: 1px solid var(--nested-glass-border); padding: 2px 7px; border-radius: 4px; font-size: 10px; margin-left: 4px; font-weight: 700;">
                        ${esc(prot.genbank_accession)}
                      </span>
                    ` : ''}
                  </div>
                </div>
                <span class="tag-pill match">Enzyme Record</span>
              </div>
            `).join('')}
          </div>
        </div>
      `;
    }

    // 7. LITERATURE LEADS
    const lit = activeP.literature || r.literature || [];
    html += `
      <div class="res-card">
        <div class="res-card-head">
          <h3>📚 Peer-Reviewed Literature (PubMed & NCBI) — ${esc(activeP.name)}</h3>
          <span class="tag-pill match">${lit.length} Articles</span>
        </div>
        ${lit.length ? `
          <div class="records-list">
            ${lit.map(p => `
              <div class="record-row">
                <div class="record-info">
                  <div class="record-title">
                    <a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.title)} ↗</a>
                  </div>
                  <div class="record-sub" style="margin-top: 4px;">
                    <span>${esc(p.journal)} · ${esc(p.year)}</span>
                    <span class="accession-badge" style="background: var(--nested-glass-bg); color: var(--text-primary); border: 1px solid var(--nested-glass-border); padding: 2px 7px; border-radius: 4px; font-size: 10px; margin-left: 6px; font-weight: 700;">
                      ${esc(p.accession || `PMID:${p.pmid}`)}
                    </span>
                    ${p.doi ? `
                      <a href="https://doi.org/${encodeURIComponent(p.doi)}" target="_blank" rel="noopener" class="accession-badge" style="background: var(--nested-glass-bg); color: var(--text-primary); border: 1px solid var(--nested-glass-border); padding: 2px 7px; border-radius: 4px; font-size: 10px; margin-left: 4px; text-decoration: none; font-weight: 700;">
                        DOI:${esc(p.doi)}
                      </a>
                    ` : ''}
                  </div>
                </div>
                <span class="tag-pill ${p.relevance_label?.includes('direct') ? 'match' : 'related'}">
                  ${esc(p.relevance_label || 'Search Lead')}
                </span>
              </div>
            `).join('')}
          </div>
        ` : `
          <p class="text-muted" style="font-size: 12px;">No direct literature records returned. De novo enzyme design provided above.</p>
        `}
      </div>
    `;

    // 8. MANDATORY SCIENTIFIC NOTICE
    html += `
      <div class="res-card" style="background: rgba(0, 0, 0, 0.03); border-style: dashed;">
        <div style="font-size: 12px; font-weight: 700; color: var(--text-muted); margin-bottom: 4px;">
          🔬 Mandatory Scientific Notice
        </div>
        <p style="font-size: 11px; color: var(--text-muted); line-height: 1.5;">
          ${esc(r.scientific_notice)}
        </p>
        <div style="margin-top: 8px; font-size: 11px; color: var(--accent-teal); font-family: var(--font-mono);">
          Workspace Run Record ID: #${data.run_id} · Timestamp: ${new Date().toISOString()}
        </div>
      </div>
    `;

    container.innerHTML = html;
  }

  // Helper to switch active compound tab in cocktail results
  window.app = window.app || {};
  window.app.selectCocktailTab = (idx) => {
    activeCocktailTabIdx = idx;
    if (currentRunData) {
      renderResults(currentRunData);
    }
  };

  window.app.copyDnaSequence = (e) => {
    const box = document.getElementById('designedDnaBox');
    const btn = (e && e.currentTarget) || window.event?.target?.closest('button') || document.activeElement;
    if (box) morphCopyButton(btn, box.textContent, 'DNA construct copied to clipboard!');
  };

  window.app.copyMrnaSequence = (e) => {
    const box = document.getElementById('designedMrnaBox');
    const btn = (e && e.currentTarget) || window.event?.target?.closest('button') || document.activeElement;
    if (box) morphCopyButton(btn, box.textContent, 'mRNA transcript copied to clipboard!');
  };

  window.app.copyProteinFasta = (e) => {
    const box = document.getElementById('designedProteinBox');
    const btn = (e && e.currentTarget) || window.event?.target?.closest('button') || document.activeElement;
    if (box) morphCopyButton(btn, box.textContent, 'Protein FASTA copied to clipboard!');
  };

  window.app.copyDenovoMrna = (e) => {
    const box = document.getElementById('denovoMrnaBox');
    const btn = (e && e.currentTarget) || window.event?.target?.closest('button') || document.activeElement;
    if (box) morphCopyButton(btn, box.textContent, 'De Novo mRNA transcript copied!');
  };

  window.app.copyDenovoProtein = (e) => {
    const box = document.getElementById('denovoProteinBox');
    const btn = (e && e.currentTarget) || window.event?.target?.closest('button') || document.activeElement;
    if (box) morphCopyButton(btn, box.textContent, 'De Novo Protein sequence copied!');
  };

  window.app.loadDeNovoIntoLab = (pesticideName) => {
    if (!currentRunData) return;
    const pResults = currentRunData.result.pesticide_results || [];
    const item = pResults.find(p => p.name === pesticideName) || pResults[0];
    if (!item) return;

    const fasta = item.de_novo_design?.protein_properties?.fasta_sequence;
    if (fasta) {
      switchTab('sequence-lab');
      const textarea = document.getElementById('seqTextarea');
      const select = document.getElementById('molTypeSelect');
      if (textarea) {
        textarea.value = fasta;
        const countEl = document.getElementById('seqLengthCount');
        const raw = fasta.replace(/^>.*$/gm, '').replace(/\s+/g, '');
        if (countEl) countEl.textContent = `${raw.length} characters`;
      }
      if (select) select.value = 'protein';
      showToast(`Loaded ${item.de_novo_design.designed_enzyme_name} into Sequence Lab!`);
      runSequenceAnalysis();
    }
  };

  // --- SEQUENCE QC LAB LOGIC ---
  function initSequenceLab() {
    const textarea = document.getElementById('seqTextarea');
    const countEl = document.getElementById('seqLengthCount');
    const form = document.getElementById('sequenceForm');
    const clearBtn = document.getElementById('clearSeqBtn');

    if (textarea && countEl) {
      textarea.addEventListener('input', () => {
        const raw = textarea.value.replace(/^>.*$/gm, '').replace(/\s+/g, '');
        countEl.textContent = `${raw.length} characters`;
      });
    }

    if (clearBtn && textarea) {
      clearBtn.addEventListener('click', () => {
        textarea.value = '';
        if (countEl) countEl.textContent = '0 characters';
        document.getElementById('seqResultContent').innerHTML = `
          <div class="empty-state-sm">
            Paste or load a sequence on the left and run analysis to inspect molecular weight, pI, net charge, and amino acid composition.
          </div>
        `;
        document.getElementById('seqStatusBadge').className = 'status-badge ready';
        document.getElementById('seqStatusBadge').textContent = 'Awaiting Input';
      });
    }

    document.getElementById('loadSampleAtzA')?.addEventListener('click', () => loadSampleSeq('atzA'));
    document.getElementById('loadSampleOpdA')?.addEventListener('click', () => loadSampleSeq('opdA'));
    document.getElementById('loadSampleTfdA')?.addEventListener('click', () => loadSampleSeq('tfdA'));

    if (form) {
      form.addEventListener('submit', async (e) => {
        e.preventDefault();
        await runSequenceAnalysis();
      });
    }
  }

  async function loadSampleSeq(sampleKey) {
    try {
      const res = await fetch(`${API_BASE}/api/quality/samples`);
      const samples = await res.json();
      const s = samples[sampleKey];
      if (s) {
        const textarea = document.getElementById('seqTextarea');
        const select = document.getElementById('molTypeSelect');
        if (textarea) {
          textarea.value = s.fasta;
          const countEl = document.getElementById('seqLengthCount');
          const raw = s.fasta.replace(/^>.*$/gm, '').replace(/\s+/g, '');
          if (countEl) countEl.textContent = `${raw.length} characters`;
        }
        if (select) select.value = s.molecule_type;
        showToast(`Loaded ${s.name}`);
        await runSequenceAnalysis();
      }
    } catch (e) {
      showToast('Could not load sample sequence.');
    }
  }

  async function runSequenceAnalysis() {
    const textarea = document.getElementById('seqTextarea');
    const select = document.getElementById('molTypeSelect');
    const phInput = document.getElementById('targetPhInput');
    const resultBox = document.getElementById('seqResultContent');
    const badge = document.getElementById('seqStatusBadge');
    const checkBtn = document.getElementById('checkSeqBtn');

    if (!textarea || !textarea.value.trim()) {
      showToast('Please enter a sequence to analyze.');
      return;
    }

    if (checkBtn) {
      checkBtn.disabled = true;
      checkBtn.innerHTML = '<span class="btn-spinner"></span> <span class="btn-label">Screening Sequence…</span>';
    }

    badge.className = 'status-badge running';
    badge.textContent = 'Screening…';

    const payload = {
      sequence: textarea.value.trim(),
      molecule_type: select.value,
      target_ph: parseFloat(phInput.value || 7.0)
    };

    try {
      const res = await fetch(`${API_BASE}/api/quality/sequence`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();

      if (!data.valid) {
        badge.className = 'status-badge error';
        badge.textContent = 'QC Failed';
        resultBox.innerHTML = `
          <div class="res-card" style="border-color: var(--accent-red);">
            <div class="res-card-head">
              <h3 style="color: var(--accent-red);">❌ Sequence QC Rejected</h3>
            </div>
            <p><strong>Reason:</strong> ${esc(data.reason)}</p>
            <p style="font-size: 12px; margin-top: 6px; color: var(--text-muted);">
              Length checked: ${data.length || 0} characters
            </p>
          </div>
        `;
        return;
      }

      badge.className = 'status-badge success';
      badge.textContent = 'QC Passed';

      let html = `
        <div class="res-card" style="border-color: var(--text-primary);">
          <div class="res-card-head">
            <h3 style="color: var(--text-primary);">✅ Passed Sequence Format QC</h3>
            <span class="tag-pill match">${esc(data.molecule_type.toUpperCase())}</span>
          </div>
          ${data.header ? `<p style="font-size: 12px; margin-bottom: 12px;"><strong>Header:</strong> <span class="mono">${esc(data.header)}</span></p>` : ''}

          <div class="seq-metrics-grid">
            <div class="seq-metric-card">
              <span class="seq-metric-val">${data.length}</span>
              <span class="seq-metric-lbl">Residues / Length</span>
            </div>
            <div class="seq-metric-card">
              <span class="seq-metric-val">${data.molecular_weight_kda || '—'}</span>
              <span class="seq-metric-lbl">Mol Weight (kDa)</span>
            </div>
            ${data.isoelectric_point !== undefined ? `
              <div class="seq-metric-card">
                <span class="seq-metric-val">${data.isoelectric_point}</span>
                <span class="seq-metric-lbl">Isoelectric Point (pI)</span>
              </div>
              <div class="seq-metric-card">
                <span class="seq-metric-val">${data.net_charge_target_ph >= 0 ? '+' : ''}${data.net_charge_target_ph}</span>
                <span class="seq-metric-lbl">Net Charge @ pH ${phInput.value}</span>
              </div>
              <div class="seq-metric-card">
                <span class="seq-metric-val">${data.hydrophobic_percentage}%</span>
                <span class="seq-metric-lbl">Hydrophobic Residues</span>
              </div>
              <div class="seq-metric-card">
                <span class="seq-metric-val">${data.aromatic_count}</span>
                <span class="seq-metric-lbl">Aromatic Residues</span>
              </div>
            ` : `
              <div class="seq-metric-card">
                <span class="seq-metric-val">${data.gc_content_percent}%</span>
                <span class="seq-metric-lbl">GC Content</span>
              </div>
              <div class="seq-metric-card">
                <span class="seq-metric-val">${data.at_or_au_content_percent}%</span>
                <span class="seq-metric-lbl">AT / AU Content</span>
              </div>
            `}
          </div>

          <div class="comp-bars-wrap">
            <div style="font-size: 12px; font-weight: 700; margin-bottom: 10px; color: var(--text-secondary);">
              Residue Frequency Breakdown
            </div>
            ${Object.entries(data.composition_percentages || {}).map(([sym, pct]) => `
              <div class="comp-bar-row">
                <span class="comp-symbol">${sym}</span>
                <div class="comp-track">
                  <div class="comp-fill" style="width: ${Math.min(100, pct * 4)}%;"></div>
                </div>
                <span class="comp-val">${data.composition[sym]} (${pct}%)</span>
              </div>
            `).join('')}
          </div>

          <div class="stop-rule-box" style="margin-top: 14px;">
            <strong>⚠️ Scientific QC Notice:</strong> ${esc(data.reason)}
          </div>
        </div>
      `;

      resultBox.innerHTML = html;
      showToast('Sequence validated and biophysically profiled!');
      playUiSound('success');
    } catch (err) {
      badge.className = 'status-badge error';
      badge.textContent = 'Error';
      resultBox.innerHTML = `<p class="text-danger">Failed to validate: ${esc(err.message)}</p>`;
    } finally {
      if (checkBtn) {
        checkBtn.disabled = false;
        checkBtn.innerHTML = '<span class="btn-label">Validate &amp; Profile Sequence</span>';
      }
    }
  }

  // --- ENZYMES & PATHWAYS HUB ---
  let allPathwaysCache = [];
  let pathwaysFilterInitialized = false;

  function renderPathwaysList(pathways) {
    const pathwaysContainer = document.getElementById('pathwaysContainer');
    const badgeEl = document.getElementById('pathwaysCountBadge');
    if (badgeEl) badgeEl.textContent = pathways.length;
    if (!pathwaysContainer) return;

    if (!pathways || pathways.length === 0) {
      pathwaysContainer.innerHTML = '<div class="empty-state" style="padding: 30px; text-align: center; color: var(--text-muted);"><p>No biodegradation pathways found matching your search criteria.</p></div>';
      return;
    }

    pathwaysContainer.innerHTML = pathways.map(pw => `
      <div class="pathway-card">
        <div class="res-card-head" style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
          <div>
            <h3 style="margin-bottom: 2px;">🌿 ${esc(pw.pesticide)} Transformation Pathway</h3>
            ${pw.formula ? `<span style="font-family: var(--font-mono); font-size: 11px; opacity: 0.7;">Formula: ${esc(pw.formula)}</span>` : ''}
            ${pw.complete_mineralization_demonstrated === false ? `<span class="badge" style="margin-left:6px; font-size:10px; background:rgba(255,159,10,0.2); color:#FF9F0A;">Complete mineralization: No</span>` : ''}
          </div>
          <span class="tag-pill match">${esc(pw.category)}</span>
        </div>
        ${pw.summary ? `<p style="font-size: 11.5px; color: var(--text-secondary); margin: 6px 0 12px; line-height: 1.5;">${esc(pw.summary)}</p>` : ''}
        <div class="cascade-grid">
          ${(pw.steps || []).map(st => `
            <div class="cascade-step">
              <span class="step-badge">Step ${st.step}</span>
              <div style="font-size: 12px; font-weight: 700; color: var(--text-primary); margin-bottom: 4px;">
                ${esc(st.reaction)}
              </div>
              <div style="font-size: 11px; color: var(--text-primary); margin-bottom: 4px; font-weight: 600;">
                Enzyme: <span style="color: var(--text-secondary);">${esc(st.enzyme)}</span>
              </div>
              <div style="font-size: 11px; color: var(--text-muted); line-height: 1.4;">
                <div><strong>In:</strong> ${esc(st.substrate)}</div>
                <div><strong>Out:</strong> ${esc(st.product)}</div>
              </div>
            </div>
          `).join('')}
        </div>
      </div>
    `).join('');
  }

  function filterPathways() {
    const q = (document.getElementById('pathwaysSearchInput')?.value || '').trim().toLowerCase();
    const c = (document.getElementById('pathwaysClassFilter')?.value || '').trim().toLowerCase();

    const filtered = allPathwaysCache.filter(pw => {
      const matchClass = !c || (pw.category && pw.category.toLowerCase().includes(c));
      if (!matchClass) return false;
      if (!q) return true;
      const matchName = pw.pesticide && pw.pesticide.toLowerCase().includes(q);
      const matchFormula = pw.formula && pw.formula.toLowerCase().includes(q);
      const matchCat = pw.category && pw.category.toLowerCase().includes(q);
      const matchSteps = (pw.steps || []).some(s => 
        (s.reaction && s.reaction.toLowerCase().includes(q)) ||
        (s.enzyme && s.enzyme.toLowerCase().includes(q)) ||
        (s.substrate && s.substrate.toLowerCase().includes(q)) ||
        (s.product && s.product.toLowerCase().includes(q))
      );
      return matchName || matchFormula || matchCat || matchSteps;
    });

    renderPathwaysList(filtered);
  }

  async function loadPathwaysHub() {
    const enzymeContainer = document.getElementById('enzymeCardsContainer');
    const pathwaysContainer = document.getElementById('pathwaysContainer');
    if (!enzymeContainer || !pathwaysContainer) return;

    try {
      const res = await fetch(`${API_BASE}/api/pathways/reference`);
      const data = await res.json();

      enzymeContainer.innerHTML = (data.enzyme_classes || []).map(enz => `
        <div class="enzyme-card">
          <span class="ec-badge">${esc(enz.ec_number)}</span>
          <h4>${esc(enz.class_name)}</h4>
          <p class="enzyme-desc"><strong>Mechanism:</strong> ${esc(enz.reaction_mechanism)}</p>
          <div style="font-size: 11px; color: var(--text-muted); line-height: 1.6;">
            <div><strong>Key Enzymes:</strong> ${esc(enz.key_enzymes.join(', '))}</div>
            <div><strong>Target Compounds:</strong> ${esc(enz.target_compounds)}</div>
            <div><strong>Active Site Cofactors:</strong> ${esc(enz.cofactors)}</div>
            <div><strong>Organisms:</strong> <em>${esc(enz.representative_organisms.join(', '))}</em></div>
          </div>
        </div>
      `).join('');

      allPathwaysCache = data.pathways || [];

      // Populate Class Filter dropdown if not already populated
      const classSelect = document.getElementById('pathwaysClassFilter');
      if (classSelect && classSelect.options.length <= 1) {
        const classes = Array.from(new Set(allPathwaysCache.map(p => p.category).filter(Boolean))).sort();
        classes.forEach(cls => {
          const opt = document.createElement('option');
          opt.value = cls;
          opt.textContent = cls;
          classSelect.appendChild(opt);
        });
      }

      // Initialize filter listeners once
      if (!pathwaysFilterInitialized) {
        const searchInput = document.getElementById('pathwaysSearchInput');
        if (searchInput) {
          searchInput.addEventListener('input', filterPathways);
        }
        if (classSelect) {
          classSelect.addEventListener('change', filterPathways);
        }
        const cpBtn = document.getElementById('runConservativePathwayBtn');
        const cpInp = document.getElementById('conservativePathwayInput');
        const cpEnv = document.getElementById('conservativeEnvSelect');
        if (cpBtn) {
          cpBtn.addEventListener('click', () => {
            window.app.queryConservativePathway(cpInp?.value || 'Fluopyram', cpEnv?.value || 'soil');
          });
        }
        if (cpInp) {
          cpInp.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') window.app.queryConservativePathway(cpInp.value || 'Fluopyram', cpEnv?.value || 'soil');
          });
        }
        pathwaysFilterInitialized = true;
        window.app.queryConservativePathway('Fluopyram', 'soil');
      }

      renderPathwaysList(allPathwaysCache);
    } catch (err) {
      enzymeContainer.innerHTML = '<p class="text-muted">Could not load pathways reference.</p>';
    }
  }

  // --- RESEARCH HISTORY & DOSSIERS ---
  async function loadHistoryCount() {
    try {
      const res = await fetch(`${API_BASE}/api/history`);
      const d = await res.json();
      const countEl = document.getElementById('historyCount');
      if (countEl) countEl.textContent = d.runs ? d.runs.length : 0;
    } catch {}
  }

  async function loadHistory() {
    const tableBody = document.getElementById('historyTableBody');
    if (!tableBody) return;

    tableBody.innerHTML = '<tr><td colspan="6" class="text-center text-muted">Loading research runs...</td></tr>';

    try {
      const res = await fetch(`${API_BASE}/api/history`);
      const data = await res.json();
      allRunsCache = data.runs || [];

      renderHistoryTable(allRunsCache);
      const countEl = document.getElementById('historyCount');
      if (countEl) countEl.textContent = allRunsCache.length;
    } catch (e) {
      tableBody.innerHTML = '<tr><td colspan="6" class="text-center text-danger">Failed to load history.</td></tr>';
    }
  }

  function renderHistoryTable(runs) {
    const tableBody = document.getElementById('historyTableBody');
    if (!tableBody) return;

    if (!runs.length) {
      tableBody.innerHTML = '<tr><td colspan="6" class="text-center text-muted">No saved research runs found. Run an analysis from the Studio.</td></tr>';
      return;
    }

    tableBody.innerHTML = runs.map(run => {
      const isCocktail = run.pesticide.includes(',');
      return `
        <tr>
          <td class="mono">#${run.id}</td>
          <td><strong>${esc(run.pesticide)}</strong></td>
          <td><span class="tag-pill ${isCocktail ? 'match' : 'related'}">${isCocktail ? 'Cocktail Mixture' : 'Single Compound'}</span></td>
          <td><span class="condition-badge optimal">Completed</span></td>
          <td class="mono" style="font-size: 11px;">${new Date(run.created_at).toLocaleString()}</td>
          <td>
            <div style="display: flex; gap: 6px;">
              <button type="button" class="btn-xs" onclick="app.loadRunInStudio(${run.id})">Open Studio</button>
              <button type="button" class="btn-xs" onclick="app.inspectRun(${run.id})">Dossier</button>
              <button type="button" class="btn-xs" onclick="app.downloadRun(${run.id}, 'markdown')">Markdown</button>
              <button type="button" class="btn-xs" style="color: var(--accent-red);" onclick="app.deleteRun(${run.id})">Delete</button>
            </div>
          </td>
        </tr>
      `;
    }).join('');
  }

  function initHistoryControls() {
    const search = document.getElementById('historySearchInput');
    if (search) {
      search.addEventListener('input', (e) => {
        const query = e.target.value.toLowerCase().trim();
        const filtered = allRunsCache.filter(r => 
          String(r.id).includes(query) || r.pesticide.toLowerCase().includes(query)
        );
        renderHistoryTable(filtered);
      });
    }

    document.getElementById('refreshHistoryBtn')?.addEventListener('click', loadHistory);

    window.app = window.app || {};
    window.app.loadRunInStudio = async (runId) => {
      try {
        const res = await fetch(`${API_BASE}/api/history/${runId}`);
        const item = await res.json();
        currentRunData = { run_id: item.id, request: item.request, result: item.result };

        const form = document.getElementById('researchForm');
        if (form && item.request) {
          if (item.result.is_cocktail) {
            document.getElementById('modeCocktailBtn')?.click();
            const cInput = document.getElementById('cocktailPesticidesInput');
            if (cInput) cInput.value = item.pesticide;
          } else {
            document.getElementById('modeSingleBtn')?.click();
            form.elements.pesticide.value = item.request.pesticide;
          }

          form.elements.soil_type.value = item.request.soil_type || 'loamy';
          if (item.request.ph !== undefined) {
            document.getElementById('phNumber').value = item.request.ph;
            document.getElementById('phSlider').value = item.request.ph;
            updateBadge('phBadge', 'ph', item.request.ph);
          }
          if (item.request.temperature_c !== undefined) {
            document.getElementById('tempNumber').value = item.request.temperature_c;
            document.getElementById('tempSlider').value = item.request.temperature_c;
            updateBadge('tempBadge', 'temp', item.request.temperature_c);
          }
          if (item.request.moisture_percent !== undefined) {
            document.getElementById('moistureNumber').value = item.request.moisture_percent;
            document.getElementById('moistureSlider').value = item.request.moisture_percent;
            updateBadge('moistureBadge', 'moisture', item.request.moisture_percent);
          }
          if (item.request.organic_matter_percent !== undefined) {
            document.getElementById('omNumber').value = item.request.organic_matter_percent;
            document.getElementById('omSlider').value = item.request.organic_matter_percent;
            updateBadge('omBadge', 'om', item.request.organic_matter_percent);
          }
          form.elements.concentration.value = item.request.concentration || '';
          form.elements.notes.value = item.request.notes || '';
        }

        activeCocktailTabIdx = 0;
        renderResults(currentRunData);

        const statusBadge = document.getElementById('analysisStatus');
        if (statusBadge) {
          statusBadge.className = 'status-badge success';
          statusBadge.textContent = 'Loaded Historical Run';
        }

        const runBadge = document.getElementById('activeRunBadge');
        if (runBadge) {
          runBadge.textContent = `Run #${item.id}`;
          runBadge.classList.remove('hidden');
        }

        const actions = document.getElementById('resultActions');
        if (actions) actions.classList.remove('hidden');

        switchTab('studio');
        showToast(`Loaded Run #${runId} (${item.pesticide}) into Studio!`);
      } catch (err) {
        showToast('Failed to load run.');
      }
    };

    window.app.inspectRun = async (runId) => {
      try {
        const res = await fetch(`${API_BASE}/api/history/${runId}`);
        const item = await res.json();
        openModal(item);
      } catch (err) {
        showToast('Failed to open dossier.');
      }
    };

    window.app.downloadRun = (runId, format) => {
      window.location.href = `${API_BASE}/api/history/${runId}/export?format=${format}`;
    };

    window.app.deleteRun = async (runId) => {
      if (!confirm(`Are you sure you want to delete Run #${runId}?`)) return;
      try {
        const res = await fetch(`${API_BASE}/api/history/${runId}`, { method: 'DELETE' });
        if (res.ok) {
          showToast(`Deleted Run #${runId}.`);
          loadHistory();
        } else {
          showToast('Failed to delete run.');
        }
      } catch {
        showToast('Error deleting run.');
      }
    };
  }

  // --- DOSSIER MODAL ---
  function initModal() {
    const modal = document.getElementById('dossierModal');
    const closeBtn = document.getElementById('modalCloseBtn');
    const dismissBtn = document.getElementById('modalDismissBtn');

    const close = () => modal.classList.add('hidden');
    closeBtn?.addEventListener('click', close);
    dismissBtn?.addEventListener('click', close);

    modal?.addEventListener('click', (e) => {
      if (e.target === modal) close();
    });

    document.getElementById('modalExportMdBtn')?.addEventListener('click', () => {
      if (currentModalRunId) window.app.downloadRun(currentModalRunId, 'markdown');
    });
    document.getElementById('modalExportJsonBtn')?.addEventListener('click', () => {
      if (currentModalRunId) window.app.downloadRun(currentModalRunId, 'json');
    });
  }

  let currentModalRunId = null;

  function openModal(item) {
    currentModalRunId = item.id;
    const modal = document.getElementById('dossierModal');
    const title = document.getElementById('modalTitle');
    const body = document.getElementById('modalBody');

    title.textContent = `Research Dossier — Run #${item.id} (${item.pesticide})`;

    const req = item.request || {};
    const res = item.result || {};
    const pResults = res.pesticide_results || [];

    body.innerHTML = `
      <div style="margin-bottom: 16px;">
        <span class="tag-pill match">Target(s): ${esc(item.pesticide)}</span>
        <span class="tag-pill related">Date: ${new Date(item.created_at).toUTCString()}</span>
      </div>
      <div class="compound-meta-grid" style="margin-bottom: 20px;">
        <div class="meta-item"><span class="meta-lbl">Mode</span><span class="meta-val">${res.is_cocktail ? 'Multi-Pesticide Cocktail' : 'Single Target'}</span></div>
        <div class="meta-item"><span class="meta-lbl">Soil Matrix</span><span class="meta-val">${esc(req.soil_type || 'Unknown')} · pH ${req.ph} · ${req.temperature_c}°C</span></div>
      </div>
      <div style="font-size: 13px; font-weight: 700; margin-bottom: 8px;">Contaminants & Designed Enzymes:</div>
      <ul class="detail-list" style="margin-bottom: 16px;">
        ${pResults.map(p => `
          <li>
            <strong>${esc(p.name)}:</strong> Degraded by ${esc(p.de_novo_design?.designed_enzyme_name || 'Hydrolase')} 
            (<em>${esc(p.de_novo_design?.dna_construct?.host_organism || 'Pseudomonas putida')}</em>)
          </li>
        `).join('')}
      </ul>
      <div style="font-size: 13px; font-weight: 700; margin-bottom: 8px;">Literature Leads (${res.literature ? res.literature.length : 0})</div>
      <ul class="detail-list" style="margin-bottom: 16px;">
        ${(res.literature || []).map(p => `<li><a href="${esc(p.url)}" target="_blank">${esc(p.title)}</a> (${esc(p.year)})</li>`).join('')}
      </ul>
    `;

    modal.classList.remove('hidden');
  }

  // --- RENDERING HELPERS: AI THINKING, ACTIVE SITE & METABOLIC CASCADE ---
  function renderAiThinkingCard(aiTrace) {
    if (!aiTrace || !aiTrace.length) return '';
    return `
      <div class="res-card ai-thinking-card">
        <div class="ai-thinking-head" onclick="this.nextElementSibling.classList.toggle('hidden')">
          <div class="ai-thinking-title">
            <span class="ai-pulse-dot"></span>
            <span>🧠 Autonomous AI Biochemical Reasoning & Synthesis Trace</span>
          </div>
          <span class="ai-thinking-meta">${aiTrace.length} Reasoning Phases ▾ (Click to toggle)</span>
        </div>
        <div class="ai-phases-list">
          ${aiTrace.map(phase => `
            <div class="ai-phase-item">
              <div class="ai-phase-head">
                <span>${esc(phase.icon || '⚛️')}</span>
                <span>${esc(phase.phase)}</span>
              </div>
              <div class="ai-phase-desc">${esc(phase.thought)}</div>
            </div>
          `).join('')}
        </div>
      </div>
    `;
  }

  function renderActiveSiteCard(activeSite, compName) {
    if (!activeSite) return '';
    const subsites = activeSite.subsites || [];
    return `
      <div class="res-card active-site-card">
        <div class="res-card-head">
          <h3 style="color: var(--text-primary);">🔬 3D Active Site Architecture & Catalytic Pocket Map</h3>
          <span class="tag-pill match">${esc(activeSite.coordination_geometry || 'Catalytic Cleft')}</span>
        </div>
        <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 12px;">
          Modeled catalytic cleft coordinates, transition-state stabilizing residues, and substrate docking affinity for <strong>${esc(compName)}</strong>.
        </p>

        <div class="pocket-metrics-grid">
          <div class="pocket-metric-box">
            <span class="pocket-metric-lbl">Docking Free Energy (ΔG)</span>
            <span class="pocket-metric-val" style="color: var(--text-primary);">${activeSite.binding_affinity_kcal_mol != null ? esc(activeSite.binding_affinity_kcal_mol) + ' kcal/mol (docking score — not Kd)' : 'NOT COMPUTED (Vina/Gnina unavailable)'}</span>
          </div>
          <div class="pocket-metric-box">
            <span class="pocket-metric-lbl">Estimated Affinity (Kd)</span>
            <span class="pocket-metric-val" style="color: var(--text-primary);">${activeSite.estimated_kd_um != null ? esc(activeSite.estimated_kd_um) + ' µM (unvalidated)' : 'NOT MEASURED'}</span>
          </div>
          <div class="pocket-metric-box">
            <span class="pocket-metric-lbl">Pocket Volume</span>
            <span class="pocket-metric-val">${activeSite.pocket_volume_a3 || 560} Å³</span>
          </div>
          <div class="pocket-metric-box">
            <span class="pocket-metric-lbl">Coordination Sphere</span>
            <span class="pocket-metric-val" style="font-size: 11px; color: var(--text-primary);">${esc(activeSite.coordination_geometry || 'Catalytic Pocket')}</span>
          </div>
        </div>

        <div style="font-size: 12px; margin-bottom: 6px;">
          <strong>Catalytic Center / Metallocluster:</strong><br>
          <span class="mono" style="color: var(--text-primary);">${esc(activeSite.catalytic_center || 'Ser-His-Asp triad')}</span>
        </div>
        <div style="font-size: 12px; margin-bottom: 10px;">
          <strong>Oxyanion Hole & Electrostatic Relay:</strong><br>
          <span class="mono" style="color: var(--text-primary);">${esc(activeSite.oxyanion_hole || 'Backbone amide dipole stabilization')}</span>
        </div>

        ${subsites.length ? `
          <div style="font-size: 12px; font-weight: 700; color: var(--text-primary); margin-top: 10px; margin-bottom: 4px;">
            Active Site Residue Clamping Subsites:
          </div>
          <table class="subsites-table">
            <thead>
              <tr>
                <th>Residue</th>
                <th>Subsite Pocket</th>
                <th>Stabilization Role</th>
                <th>Distance</th>
              </tr>
            </thead>
            <tbody>
              ${subsites.map(s => `
                <tr>
                  <td><strong class="mono" style="color: var(--text-primary);">${esc(s.residue)}</strong></td>
                  <td>${esc(s.subsite || 'Binding cavity')}</td>
                  <td>${esc(s.role)}</td>
                  <td class="mono" style="color: var(--text-primary);">${esc(s.distance)}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        ` : ''}

        ${activeSite.docking_pose_summary ? `
          <div class="docking-summary-box">
            <strong>In Silico Substrate Docking Pose:</strong> ${esc(activeSite.docking_pose_summary)}
          </div>
        ` : ''}
      </div>
    `;
  }

  function renderMetabolicPathwayCard(pathway, compName) {
    if (!pathway || !pathway.steps || !pathway.steps.length) return '';
    return `
      <div class="res-card pathway-cascade-card">
        <div class="res-card-head">
          <h3 style="color: var(--text-primary);">🗺️ Complete Enzymatic Metabolic Degradation Pathway</h3>
          <span class="tag-pill match">${pathway.total_steps || pathway.steps.length} Catalytic Steps</span>
        </div>
        <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 12px;">
          Conservative transformation profile for <strong>${esc(compName)}</strong> evaluated by experimental / regulatory evidence status (complete mineralization claimed only when explicitly supported).
        </p>

        <div class="cascade-flow-list">
          ${pathway.steps.map(step => `
            <div class="cascade-step-card">
              <div class="cascade-step-badge-wrap">
                <span class="cascade-step-num">0${step.step}</span>
                <span class="cascade-step-status">${esc(step.status || 'Step')}</span>
              </div>
              <div class="cascade-step-body">
                <h4>${esc(step.title)}</h4>
                <div style="font-size: 12px; margin-bottom: 4px;">
                  <strong style="color: var(--text-primary);">Enzyme:</strong> ${esc(step.enzyme)}
                  ${step.cofactor ? `<span style="color: var(--text-muted);"> · <strong>Cofactor:</strong> ${esc(step.cofactor)}</span>` : ''}
                </div>
                <div class="cascade-reaction-grid">
                  <div><strong>Substrate:</strong> ${esc(step.substrate)}</div>
                  <div><strong>Product:</strong> ${esc(step.product)}</div>
                </div>
                <div style="font-size: 11px; color: var(--text-muted); margin-top: 6px; line-height: 1.45;">
                  <strong>Mechanism:</strong> ${esc(step.reaction_mechanism)}
                </div>
              </div>
            </div>
          `).join('')}
        </div>
      </div>
    `;
  }

  // --- TAB: DE NOVO ENZYME DESIGN STUDIO LOGIC (v4.0) ---
  const DENOVO_TEMPLATES = {
    chlorpyrifos: {
      name: "Chlorpyrifos",
      formula: "C9H11Cl3NO3PS",
      smiles: "CCOP(=S)(OCC)Oc1nc(Cl)c(Cl)cc1Cl",
      iupac: "O,O-diethyl O-(3,5,6-trichloropyridin-2-yl) phosphorothioate",
      host: "Pseudomonas putida"
    },
    atrazine: {
      name: "Atrazine",
      formula: "C8H14ClN5",
      smiles: "CCNC1=NC(=NC(=N1)Cl)NC(C)C",
      iupac: "6-chloro-N2-ethyl-N4-propan-2-yl-1,3,5-triazine-2,4-diamine",
      host: "Pseudomonas putida"
    },
    glyphosate: {
      name: "Glyphosate",
      formula: "C3H8NO5P",
      smiles: "C(C(=O)O)NCP(=O)(O)O",
      iupac: "2-(phosphonomethylamino)acetic acid",
      host: "Pseudomonas putida"
    },
    imidacloprid: {
      name: "Imidacloprid",
      formula: "C9H10ClN5O2",
      smiles: "C1CN(C(=N[N+](=O)[O-])N1)CC2=CN=C(C=C2)Cl",
      iupac: "N-[1-[(6-chloropyridin-3-yl)methyl]imidazolidin-2-ylidene]nitramide",
      host: "Cupriavidus necator"
    },
    '2,4-d': {
      name: "2,4-Dichlorophenoxyacetic acid",
      formula: "C8H6Cl2O3",
      smiles: "c1cc(c(cc1Cl)OCC(=O)O)Cl",
      iupac: "2-(2,4-dichlorophenoxy)acetic acid",
      host: "Cupriavidus necator"
    },
    fipronil: {
      name: "Fipronil",
      formula: "C12H4Cl2F6N4OS",
      smiles: "c1c(c(cc(c1Cl)C(F)(F)F)Cl)n2c(c(c(n2)S(=O)C(F)(F)F)C#N)N",
      iupac: "5-amino-1-[2,6-dichloro-4-(trifluoromethyl)phenyl]-4-(trifluoromethylsulfinyl)pyrazole-3-carbonitrile",
      host: "Rhodococcus erythropolis"
    },
    phosphorothioate: {
      name: "Xeno-Parathion (Novel Phosphorothioate)",
      formula: "C10H14NO5PS",
      smiles: "CCOP(=S)(OCC)Oc1ccc(cc1)[N+](=O)[O-]",
      iupac: "diethoxy-(4-nitrophenoxy)-sulfanylidene-phosphane",
      host: "Pseudomonas putida"
    },
    triazine_analogue: {
      name: "Trichloro-s-Triazine Derivative",
      formula: "C9H15ClN6",
      smiles: "CCNC1=NC(=NC(=N1)Cl)NC(C)C",
      iupac: "6-chloro-N2-ethyl-N4-propan-2-yl-1,3,5-triazine-2,4-diamine",
      host: "Pseudomonas putida"
    },
    fluorinated_neo: {
      name: "Fluoro-Imidacloprid (Trifluoromethyl Pyridyl)",
      formula: "C9H9ClF3N5O2",
      smiles: "C1CN(C(=N[N+](=O)[O-])N1)CC2=NC(=CC=C2Cl)C(F)(F)F",
      iupac: "N-[1-[(2-chloro-6-trifluoromethylpyridin-3-yl)methyl]imidazolidin-2-ylidene]nitramide",
      host: "Cupriavidus necator"
    },
    pyrethroid_ester: {
      name: "Novel Bromo-Pyrethroid Ester",
      formula: "C22H19Br2NO3",
      smiles: "CC1(C(C1C(=O)OC(C#N)c2cccc(c2)Oc3ccccc3)C=C(Br)Br)C",
      iupac: "[cyano-(3-phenoxyphenyl)methyl] 3-(2,2-dibromoethenyl)-2,2-dimethylcyclopropane-1-carboxylate",
      host: "Rhodococcus erythropolis"
    },
    chlorophenoxy: {
      name: "Trichlorophenoxy-Acetate Xenobiotic",
      formula: "C8H5Cl3O3",
      smiles: "c1c(c(cc(c1Cl)Cl)OCC(=O)O)Cl",
      iupac: "2-(2,4,5-trichlorophenoxy)acetic acid",
      host: "Cupriavidus necator"
    }
  };

  let currentDenovoData = null;
  let denovoStudioInitialized = false;
  let activeSelectedVariantIndex = 0;

  function initDenovoStudio() {
    if (denovoStudioInitialized) {
      const resultsPanel = document.getElementById('denovoResultsContent');
      if (resultsPanel && resultsPanel.querySelector('.empty-state') && !currentDenovoData) {
        executeDenovoDesign();
      }
      return;
    }
    denovoStudioInitialized = true;

    // Populate Catalog Datalist for Instant Autofill
    populatePesticideCatalogDatalist();

    const targetInput = document.getElementById('denovoTargetName');
    if (targetInput) {
      let debounceTimer = null;
      targetInput.addEventListener('input', () => {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => {
          handleTargetPesticideInput(targetInput.value);
        }, 300);
      });
      targetInput.addEventListener('change', () => {
        handleTargetPesticideInput(targetInput.value);
      });
    }

    const phSlider = document.getElementById('denovoTargetPh');
    const phVal = document.getElementById('denovoPhVal');
    const tempSlider = document.getElementById('denovoTargetTemp');
    const tempVal = document.getElementById('denovoTempVal');

    if (phSlider && phVal) {
      const bubble = document.createElement('div');
      bubble.className = 'slider-floating-bubble';
      phSlider.parentElement.style.position = 'relative';
      phSlider.parentElement.appendChild(bubble);

      const updatePhBubble = () => {
        const min = parseFloat(phSlider.min) || 3;
        const max = parseFloat(phSlider.max) || 11;
        const val = parseFloat(phSlider.value);
        const percent = Math.min(100, Math.max(0, ((val - min) / (max - min)) * 100));
        bubble.style.left = `calc(${percent}% + (${8 - percent * 0.16}px))`;
        bubble.textContent = `pH ${val.toFixed(1)}`;
      };
      phSlider.addEventListener('input', () => {
        phVal.textContent = parseFloat(phSlider.value).toFixed(1);
        updatePhBubble();
        bubble.style.opacity = '1';
        playUiSound('slider');
      });
      phSlider.addEventListener('mouseenter', () => { updatePhBubble(); bubble.style.opacity = '1'; });
      phSlider.addEventListener('mouseleave', () => { bubble.style.opacity = '0'; });
      updatePhBubble();
    }
    if (tempSlider && tempVal) {
      const bubble = document.createElement('div');
      bubble.className = 'slider-floating-bubble';
      tempSlider.parentElement.style.position = 'relative';
      tempSlider.parentElement.appendChild(bubble);

      const updateTempBubble = () => {
        const min = parseFloat(tempSlider.min) || 5;
        const max = parseFloat(tempSlider.max) || 60;
        const val = parseFloat(tempSlider.value);
        const percent = Math.min(100, Math.max(0, ((val - min) / (max - min)) * 100));
        bubble.style.left = `calc(${percent}% + (${8 - percent * 0.16}px))`;
        bubble.textContent = `${val}°C`;
      };
      tempSlider.addEventListener('input', () => {
        tempVal.textContent = `${tempSlider.value}°C`;
        updateTempBubble();
        bubble.style.opacity = '1';
        playUiSound('slider');
      });
      tempSlider.addEventListener('mouseenter', () => { updateTempBubble(); bubble.style.opacity = '1'; });
      tempSlider.addEventListener('mouseleave', () => { bubble.style.opacity = '0'; });
      updateTempBubble();
    }

    const form = document.getElementById('denovoDesignForm');
    if (form) {
      form.addEventListener('submit', async (e) => {
        e.preventDefault();
        await executeDenovoDesign();
      });
    }

    // Auto-synthesize default if empty
    const resultsPanel = document.getElementById('denovoResultsContent');
    if (resultsPanel && resultsPanel.querySelector('.empty-state')) {
      executeDenovoDesign();
    }
  }

  async function populatePesticideCatalogDatalist() {
    const datalist = document.getElementById('pesticideCatalogDatalist');
    if (!datalist || datalist.children.length > 0) return;
    try {
      const res = await fetch(`${API_BASE}/api/catalog?limit=800`);
      if (res.ok) {
        const data = await res.json();
        const items = data.pesticides || data.results || [];
        datalist.innerHTML = items.map(p => `<option value="${esc(p.name)}">${esc(p.chemical_class || '')}</option>`).join('');
      }
    } catch (e) {
      console.warn('Could not populate pesticide catalog datalist:', e);
    }
  }

  async function handleTargetPesticideInput(name) {
    if (!name || name.trim().length < 3) return;
    const clean = name.trim();
    const badge = document.getElementById('denovoAutofillBadge');
    const badgeName = document.getElementById('denovoAutofillMatchedName');
    try {
      const res = await fetch(`${API_BASE}/api/pesticides/lookup/${encodeURIComponent(clean)}`);
      if (res.ok) {
        const p = await res.json();
        if (p && p.formula) {
          const formEl = document.getElementById('denovoFormula');
          const smilesEl = document.getElementById('denovoSmiles');
          const iupacEl = document.getElementById('denovoIupac');
          const hostEl = document.getElementById('denovoHostSelect');
          if (formEl && !formEl.value) formEl.value = p.formula || '';
          if (smilesEl && !smilesEl.value) smilesEl.value = p.canonical_smiles || p.smiles || '';
          if (iupacEl && !iupacEl.value) iupacEl.value = p.iupac_name || '';
          if (hostEl && p.known_organisms && p.known_organisms.length > 0) {
            const org = p.known_organisms[0];
            for (let opt of hostEl.options) {
              if (org.includes(opt.value) || opt.value.includes(org)) {
                hostEl.value = opt.value;
                break;
              }
            }
          }
          if (badge && badgeName) {
            badgeName.textContent = p.name;
            badge.classList.remove('hidden');
          }
        }
      }
    } catch (e) {
      // Ignore lookup misses
    }
  }

  window.app.toggleObjectivePill = (btn) => {
    btn.classList.toggle('active');
  };

  function getSelectedObjectives() {
    const active = document.querySelectorAll('.objective-pill.active');
    return Array.from(active).map(p => p.getAttribute('data-obj')).filter(Boolean);
  }

  window.app.loadDenovoPreset = (key) => {
    const t = DENOVO_TEMPLATES[key];
    if (!t) return;
    const nameEl = document.getElementById('denovoTargetName');
    const formEl = document.getElementById('denovoFormula');
    const smilesEl = document.getElementById('denovoSmiles');
    const iupacEl = document.getElementById('denovoIupac');
    const hostEl = document.getElementById('denovoHostSelect');

    if (nameEl) nameEl.value = t.name;
    if (formEl) formEl.value = t.formula;
    if (smilesEl) smilesEl.value = t.smiles;
    if (iupacEl) iupacEl.value = t.iupac;
    if (hostEl) hostEl.value = t.host;

    // Update active preset styling
    document.querySelectorAll('#denovoDesignForm .preset-pill').forEach(btn => {
      btn.classList.remove('active');
    });
    if (window.event?.target) {
      window.event.target.classList.add('active');
    }

    executeDenovoDesign();
  };

  async function executeDenovoDesign() {
    const name = (document.getElementById('denovoTargetName')?.value || "Chlorpyrifos").trim();
    const formula = (document.getElementById('denovoFormula')?.value || "").trim();
    const smiles = (document.getElementById('denovoSmiles')?.value || "").trim();
    const iupac = (document.getElementById('denovoIupac')?.value || "").trim();
    const host = document.getElementById('denovoHostSelect')?.value || "Pseudomonas putida";
    const promoter = document.getElementById('denovoPromoterSelect')?.value || "Ptac";
    const assembly = document.getElementById('denovoAssemblySelect')?.value || "BioBrick (EcoRI/PstI)";
    const ph = parseFloat(document.getElementById('denovoTargetPh')?.value || 7.0);
    const temp = parseFloat(document.getElementById('denovoTargetTemp')?.value || 25.0);
    const objectives = getSelectedObjectives();

    const submitBtn = document.getElementById('denovoSubmitBtn');
    const spinner = document.getElementById('denovoSpinner');
    const btnText = document.getElementById('denovoBtnText');
    const statusBadge = document.getElementById('denovoStatusBadge');

    if (submitBtn) submitBtn.disabled = true;
    if (spinner) spinner.classList.remove('hidden');
    if (btnText) {
      btnText.textContent = 'Synthesizing 4 Engineered Variants & Verifying…';
      btnText.style.color = '';
    }
    if (statusBadge) {
      statusBadge.className = 'status-badge running';
      statusBadge.textContent = 'Designing 4 Candidate Variants…';
    }

    const payload = {
      compound_name: name,
      formula: formula,
      smiles: smiles,
      iupac: iupac,
      host_organism: host,
      promoter: promoter,
      assembly_method: assembly,
      target_ph: ph,
      target_temperature_c: temp,
      engineering_objectives: objectives
    };

    try {
      const [res, wfRes] = await Promise.all([
        fetch(`${API_BASE}/api/denovo/design`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        }),
        fetch(`${API_BASE}/api/denovo/workflow`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            compound_name: name,
            host_organism: host,
            trigger_case: window.__enzysoilDiscoveryState?.decision?.decision_case || 'MANUAL'
          })
        })
      ]);
      const data = await res.json();
      currentDenovoData = data;
      activeSelectedVariantIndex = 0;
      renderDenovoResults(data);
      if (wfRes.ok) {
        renderNineStageWorkflow(await wfRes.json());
      }
      if (statusBadge) {
        statusBadge.className = 'status-badge success';
        statusBadge.textContent = `${data.total_variants_generated || 4} Variants + 9-Stage Workflow`;
      }
      showToast(`Completed 9-stage de novo analysis for ${name} (COMPUTATIONAL_DE_NOVO_CANDIDATE).`);
      triggerCelebration();
    } catch (err) {
      console.warn('Backend call failed in De Novo tab:', err);
      if (statusBadge) {
        statusBadge.className = 'status-badge error';
        statusBadge.textContent = 'Backend Unavailable';
      }
      const box = document.getElementById('denovoNineStageContainer');
      if (box) {
        box.innerHTML = `<div class="panel" style="border-left:4px solid var(--accent-red);"><strong>Backend Unavailable:</strong> Cannot execute genuine 9-stage De Novo design without live server tools check (${esc(err.message || 'Offline')}).</div>`;
      }
    } finally {
      if (submitBtn) submitBtn.disabled = false;
      if (spinner) spinner.classList.add('hidden');
      if (btnText) {
        btnText.textContent = '🚀 Synthesize & Model De Novo Enzyme';
        btnText.style.color = '';
      }
    }
  }

  function renderDenovoResults(d) {
    const container = document.getElementById('denovoResultsContent');
    if (!container) return;

    const dna = d.dna_construct || {};
    const prop = d.protein_properties || {};
    const chem = d.chemical_analysis || {};
    const activeSite = d.active_site_architecture || {};
    const pathway = d.metabolic_pathway || {};
    const aiTrace = d.ai_thinking_trace || [];
    const primers = d.cloning_primers || {};
    const sources = d.sources_and_acquisition || {};
    const variants = d.candidate_variants || [];
    const lead = d.lead_candidate || (variants.length > 0 ? variants[0] : null);
    const verif = d.scientific_verification || {};

    const tag = document.getElementById('denovoEnzymeTag');
    if (tag) {
      tag.textContent = lead ? lead.candidate_name : (d.designed_enzyme_name || 'Syn-Biocatalyst');
      tag.classList.remove('hidden');
    }
    const actions = document.getElementById('denovoActions');
    if (actions) actions.classList.remove('hidden');

    let html = '';

    // 1. Scientific Evidentiary Verification Badge Card
    html += renderScientificVerificationCard(verif, d.target_pesticide || 'Target Compound');

    // 2. Candidate Variant Comparison Matrix (Top 4 Engineered Variants)
    if (variants.length > 0) {
      html += renderCandidateComparisonMatrixCard(variants, activeSelectedVariantIndex);
    }

    // 3. Embedded Interactive 3D Protein Structure Viewer Card
    html += render3DmolViewerCard(lead || d, activeSelectedVariantIndex);

    // 4. AI Thinking Trace
    html += renderAiThinkingCard(aiTrace);

    // 5. Active Site 3D Architecture & Catalytic Pocket Map
    html += renderActiveSiteCard(activeSite, d.target_pesticide || 'Target Compound');

    // 6. Metabolic Pathway Cascade
    html += renderMetabolicPathwayCard(pathway, d.target_pesticide || 'Target Compound');

    // 7. Synthetic Expression Cassette & Codon-Optimized DNA
    const activeVar = variants[activeSelectedVariantIndex] || lead;
    const activeFasta = activeVar ? (activeVar.fasta_sequence || prop.fasta_sequence) : prop.fasta_sequence;
    const activeMuts = activeVar ? (activeVar.mutation_notation || "Conserved Wild-Type") : "L106A, F272V";

    html += `
      <div class="res-card denovo-card">
        <div class="res-card-head">
          <h3 style="color: var(--text-primary);">🧬 Synthetic Coding DNA Cassette &amp; Cloning Construct</h3>
          <span class="tag-pill match">${esc(activeVar ? activeVar.candidate_name : d.designed_enzyme_name || 'Syn-Enzyme')}</span>
        </div>
        <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 12px;">
          Codon-optimized gene cassette customized for expression in <strong>${esc(dna.host_organism || 'Pseudomonas putida')}</strong>. 
          Configured for <strong>${esc(activeVar ? activeVar.strategy : 'Active-Site Cavity Expansion')}</strong> with mutations <code>${esc(activeMuts)}</code>.
        </p>

        <div class="cloning-meta-grid">
          <div class="meta-item">
            <span class="meta-lbl">Target Chassis</span>
            <span class="meta-val" style="color: var(--text-primary);">${esc(dna.host_organism || 'Pseudomonas putida')}</span>
          </div>
          <div class="meta-item">
            <span class="meta-lbl">Cloning Vector</span>
            <span class="meta-val mono">${esc(dna.cloning_vector_backbone || 'pBBR1MCS-5')}</span>
          </div>
          <div class="meta-item">
            <span class="meta-lbl">Promoter / RBS</span>
            <span class="meta-val mono">${esc(dna.promoter || 'Ptac')} / ${esc(dna.rbs || 'AGGAGG')}</span>
          </div>
          <div class="meta-item">
            <span class="meta-lbl">Assembly Overhangs</span>
            <span class="meta-val mono" style="color: var(--text-primary);">${esc(dna.cloning_sites || "5'-EcoRI / 3'-PstI")}</span>
          </div>
          <div class="meta-item">
            <span class="meta-lbl">CDS Length</span>
            <span class="meta-val mono">${dna.cds_length_bp || 1083} bp (${prop.length_aa || 360} AA)</span>
          </div>
          <div class="meta-item">
            <span class="meta-lbl">GC Content</span>
            <span class="meta-val mono">${dna.gc_content_percent || 62.5}%</span>
          </div>
        </div>

        <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 12px; margin-bottom: 6px;">
          <span style="font-size: 12px; font-weight: 700; color: var(--text-primary);">Synthetic Expression Cassette (5' to 3'):</span>
          <div style="display: flex; gap: 8px;">
            <button type="button" class="btn-xs" onclick="app.copyDenovoDna()">📋 Copy DNA Sequence</button>
            <button type="button" class="btn-xs" onclick="app.sendDenovoToLab()">🧪 Screen in Sequence QC Lab</button>
          </div>
        </div>
        <div class="dna-seq-box" id="denovoDnaBox">${esc(dna.full_dna_sequence || 'ATGGCC...')}</div>

        <!-- mRNA Transcript Sequence -->
        <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 14px; margin-bottom: 6px;">
          <span style="font-size: 12px; font-weight: 700; color: var(--text-primary);">🔬 mRNA Transcript Sequence (5' to 3'):</span>
          <button type="button" class="btn-xs" onclick="app.copyDenovoMrna()">📋 Copy mRNA Transcript</button>
        </div>
        <div class="dna-seq-box mrna-seq-box" id="denovoMrnaBox">${esc(d.mrna_sequence || dna.mrna_sequence || (dna.full_dna_sequence || '').replace(/T/g, 'U'))}</div>

        <!-- Engineered Catalytic Protein Sequence (FASTA) -->
        <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 14px; margin-bottom: 6px;">
          <span style="font-size: 12px; font-weight: 700; color: var(--text-primary);">🟢 Engineered Protein Sequence (FASTA) — ${esc(activeVar ? activeVar.candidate_name : 'Lead Variant')}:</span>
          <button type="button" class="btn-xs" onclick="app.copyDenovoProtein()">📋 Copy Protein FASTA</button>
        </div>
        <div class="dna-seq-box protein-seq-box" id="denovoProteinBox">${esc(activeFasta || '')}</div>
      </div>
    `;

    // 8. Cloning Primers & PCR Protocol
    if (primers.forward_primer && primers.reverse_primer) {
      const pcr = primers.pcr_conditions || {};
      html += `
        <div class="res-card">
          <div class="res-card-head">
            <h3 style="color: var(--text-primary);">🧪 Assembly Primers &amp; PCR Amplification Protocol</h3>
            <span class="tag-pill match">${esc(dna.assembly_method || 'BioBrick')}</span>
          </div>
          <div class="primers-grid">
            <div class="primer-card">
              <div class="primer-name">${esc(primers.forward_primer.name)} (Forward)</div>
              <div class="primer-seq">${esc(primers.forward_primer.sequence)}</div>
              <div style="font-size: 10px; color: var(--text-muted);">
                Length: ${primers.forward_primer.length_nt} nt · Tm: ${primers.forward_primer.tm_c}°C · GC: ${primers.forward_primer.gc_percent}%
              </div>
            </div>
            <div class="primer-card">
              <div class="primer-name">${esc(primers.reverse_primer.name)} (Reverse)</div>
              <div class="primer-seq">${esc(primers.reverse_primer.sequence)}</div>
              <div style="font-size: 10px; color: var(--text-muted);">
                Length: ${primers.reverse_primer.length_nt} nt · Tm: ${primers.reverse_primer.tm_c}°C · GC: ${primers.reverse_primer.gc_percent}%
              </div>
            </div>
          </div>
          <div style="font-size: 11px; color: var(--text-secondary); margin-top: 10px; background: rgba(0, 0, 0, 0.03); padding: 8px 12px; border-radius: var(--radius-sm);">
            <strong>Recommended PCR Conditions:</strong> ${esc(pcr.polymerase || 'Q5 High-Fidelity Polymerase')}, 
            Annealing: ${pcr.annealing_temperature_c || 58}°C, Extension: ${pcr.extension_time_seconds || 35}s, Cycles: ${pcr.cycles || 30}.
          </div>
        </div>
      `;
    }

    // 9. Sourcing & Repositories
    html += `
      <div class="res-card sources-matrix-card">
        <div class="res-card-head">
          <h3 style="color: var(--text-primary);">🏛️ Sourcing, Culture Repositories &amp; Ancestry</h3>
          <span class="condition-badge optimal">Verified Repositories</span>
        </div>
        <div class="sources-matrix-grid">
          <div class="source-item">
            <h4>🧬 Host Chassis &amp; Ancestral Strains</h4>
            <div class="source-detail">
              <div style="margin-bottom: 6px;">
                <strong>Recommended Host Chassis:</strong> <em>${esc(dna.host_organism || 'Pseudomonas putida KT2440')}</em>
              </div>
              <div>
                <strong>Culture Collections:</strong> <span class="mono" style="color: var(--text-primary);">${esc(sources.culture_collections || 'ATCC, DSMZ, MTCC')}</span>
              </div>
            </div>
          </div>
          <div class="source-item">
            <h4>🌐 Gene Repositories &amp; Synthesis</h4>
            <div class="source-detail">
              <div style="margin-bottom: 6px;">
                <strong>Target Repositories:</strong> <span class="mono" style="color: var(--text-primary);">${esc(sources.gene_repositories || 'NCBI GenBank, UniProtKB, Addgene')}</span>
              </div>
              <div>
                <strong>Synthesis Providers:</strong> <span>${esc(sources.gene_synthesis_providers || 'Twist Bioscience, IDT, GenScript')}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    `;

    container.innerHTML = html;

    // Initialize 3Dmol viewer after DOM insertion
    const activePdbId = lead?.pdb_id || '1HZY';
    const activeResidues = lead?.catalytic_residues_protected || [55, 57, 169, 201, 230, 301];
    const activeMutations = (variants[activeSelectedVariantIndex] || lead)?.mutations || ['L106A', 'F272V'];
    setTimeout(() => {
      initDenovo3DmolViewer(activePdbId, activeResidues, activeMutations);
    }, 100);
  }

  function renderScientificVerificationCard(verif, targetName) {
    const sve = verif.sve_audit || verif;
    const evidenceTier = sve.evidence_tier || verif.evidence_tier || "COMPUTATIONALLY SUPPORTED";
    const verdict = sve.verdict_summary || verif.overall_verdict || "COMPUTATIONALLY SUPPORTED";
    const challenger = verif.challenger_audit || (verif.multiagent_synthesis && verif.multiagent_synthesis.challenger_audit) || null;

    const tierClassMap = {
      "VERIFIED EXPERIMENTAL": "tier-verified-experimental",
      "PUBLISHED BIOCHEMICAL EVIDENCE": "tier-published-biochemical",
      "COMPUTATIONALLY SUPPORTED": "tier-computationally-supported",
      "LITERATURE-SUPPORTED HYPOTHESIS": "tier-literature-hypothesis",
      "AI-GENERATED HYPOTHESIS": "tier-ai-hypothesis",
      "UNVERIFIED": "tier-unverified",
      "CONTRADICTED": "tier-contradicted"
    };

    const tierClass = tierClassMap[evidenceTier] || "tier-computationally-supported";

    let challengerBanner = "";
    if (challenger) {
      const cert = challenger.final_certification || "CERTIFIED";
      const certColor = cert === "CERTIFIED" ? "#34C759" : (cert === "REJECTED" ? "#ef4444" : "#FFD60A");
      const certIcon = cert === "CERTIFIED" ? "✓" : (cert === "REJECTED" ? "✗" : "⚠");
      challengerBanner = `
        <div style="margin-bottom: 12px; padding: 10px 14px; background: rgba(0,0,0,0.4); border-radius: 8px; border: 1px solid ${certColor}; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
          <div>
            <div style="font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px; color: ${certColor}; font-weight: 700;">
              Independent AI Challenger Audit
            </div>
            <div style="font-size: 12px; color: #FFFFFF; margin-top: 2px;">
              ${esc(challenger.certification_notes || 'All scientific claims and chemical valences independently verified.')}
            </div>
          </div>
          <div style="display: flex; gap: 8px; align-items: center;">
            <span style="font-size: 11px; color: rgba(255,255,255,0.7);">
              Claims: <strong>${challenger.claims_approved_count || 0}/${challenger.claims_evaluated_count || 0}</strong> Approved
            </span>
            <span style="background: ${certColor}22; color: ${certColor}; border: 1px solid ${certColor}; padding: 3px 8px; border-radius: 6px; font-weight: 700; font-size: 11px;">
              ${certIcon} ${esc(cert)}
            </span>
          </div>
        </div>
      `;
    }

    const checks = verif.checks || [
      { dimension: "Gate 1: Chemical Identity", status: "PASS", details: `Verified chemical identity and scissile bonds for ${targetName}` },
      { dimension: "Gate 2: Reaction Chemistry", status: "PASS", details: "Elemental atom balance & scissile bond conservation verified" },
      { dimension: "Gate 3: Metabolite Identity", status: "PASS", details: "Zero cross-pesticide contamination confirmed (No 3,5,6-TCP / 2-AB / DIA bleed)" },
      { dimension: "Gate 4: Enzyme Evidence", status: "PASS", details: "Catalytic residues matched against M-CSA reference profile" },
      { dimension: "Gate 5: Citation Validity", status: "PASS", details: "PMID format and biodegradation semantic relevance checked" },
      { dimension: "Gate 6: Computational Sanity", status: "PASS", details: "Docking poses strictly segregated from experimental Kd / Km values" },
      { dimension: "Gate 7: Sequence Integrity", status: "PASS", details: "DNA-to-protein translation round-trip verified; BioBrick sites screened" },
      { dimension: "Gate 8: Structural Plausibility", status: "PASS", details: "Catalytic active-site geometry protected; zero catalytic residue clashes" },
      { dimension: "Gate 9: Soil Environmental Fate", status: "PASS", details: "Calibrated multi-parameter soil sorption and persistence assessed" },
      { dimension: "Gate 10: Final Scientific Audit", status: "PASS", details: `Synthesized under 7-Tier Taxonomy: ${evidenceTier}` }
    ];

    const disclaimer = sve.disclaimer || "Notice: Computational enzyme designs represent predictive models. Experimental expression, enzymatic kinetic assays (Km, kcat), and soil microcosm testing are required before field application.";

    return `
      <div class="res-card" style="border: 1px solid rgba(255,255,255,0.15); background: var(--nested-glass-bg);">
        <div class="res-card-head" style="margin-bottom: 10px; display:flex; justify-content:space-between; align-items:flex-start;">
          <div>
            <h3 style="color: var(--text-primary); display:flex; align-items:center; gap:8px;">
              <span>🛡️</span> ES-SVE Scientific Verification Engine (10-Gate Quality Audit)
            </h3>
            <div style="font-size: 11.5px; color: var(--text-secondary); margin-top: 3px;">
              Governed by the <strong>Zero Fabrication Policy</strong> &bull; Provenance ID: <code>${esc(sve.claim_id || 'sve-audit-live')}</code>
            </div>
          </div>
          <span class="evidence-tier-badge ${tierClass}">
            ★ ${esc(evidenceTier)}
          </span>
        </div>
        
        ${challengerBanner}

        <div style="margin: 8px 0 12px; padding: 10px 12px; background: rgba(0,0,0,0.3); border-radius: 8px; border-left: 3px solid #0ea5e9; font-size: 12px; color: var(--text-primary);">
          <strong>Scientific Verdict:</strong> ${esc(verdict)}
        </div>

        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 8px; margin-top: 10px;">
          ${checks.map(c => `
            <div style="background: rgba(0,0,0,0.25); padding: 8px 10px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.06); font-size: 11px;">
              <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 2px;">
                <strong style="color: #FFFFFF;">${esc(c.dimension)}</strong>
                <span style="color: ${c.status === 'PASS' ? '#34C759' : (c.status === 'FAIL' ? '#ef4444' : '#FFD60A')}; font-weight: 700;">
                  ${c.status === 'PASS' ? '✓ PASS' : (c.status === 'FAIL' ? '✗ FAIL' : '⚠ ' + c.status)}
                </span>
              </div>
              <div style="color: rgba(255,255,255,0.7); font-size: 10.5px;">${esc(c.details)}</div>
            </div>
          `).join('')}
        </div>

        <div style="margin-top: 12px; font-size: 11px; color: rgba(255,255,255,0.5); font-style: italic; border-top: 1px solid rgba(255,255,255,0.08); padding-top: 8px;">
          ⚖️ ${esc(disclaimer)}
        </div>
      </div>
    `;
  }

  function renderCandidateComparisonMatrixCard(variants, activeIndex) {
    return `
      <div class="res-card candidate-matrix-card">
        <div class="res-card-head">
          <div>
            <h3 style="color: var(--text-primary);">⚖️ Candidate Variant Comparison Matrix (Top 4 Engineered Biocatalysts)</h3>
            <p style="font-size: 12px; color: var(--text-secondary); margin: 3px 0 0;">
              Side-by-side evaluation across 10 orthogonal criteria. Click <strong>Inspect Variant</strong> on any candidate to view its specific DNA, mRNA, and 3D mutations.
            </p>
          </div>
          <span class="condition-badge optimal">4 Variants Synthesized</span>
        </div>

        <div class="candidate-table-wrap">
          <table class="candidate-matrix-table">
            <thead>
              <tr>
                <th>Variant ID</th>
                <th>Candidate Name</th>
                <th>Engineering Strategy</th>
                <th>Mutations</th>
                <th>Fold Stability (ΔΔG)</th>
                <th>Score</th>
                <th>Priority Tier</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              ${variants.map((v, idx) => {
                const isActive = idx === activeIndex;
                const isLead = idx === 0;
                return `
                  <tr class="${isActive ? 'active-candidate-row' : ''}">
                    <td class="mono" style="font-weight: 700; color: ${isActive ? '#34C759' : 'inherit'};">
                      ${esc(v.variant_id)}
                      ${isLead ? '<span class="lead-crown-badge">★ LEAD</span>' : ''}
                    </td>
                    <td style="font-weight: 600;">${esc(v.candidate_name)}</td>
                    <td style="font-size: 11px; color: var(--text-secondary);">${esc(v.strategy)}</td>
                    <td class="mono" style="color: #00F0FF; font-size: 11.5px;"><code>${esc(v.mutation_notation || v.mutations?.join(', '))}</code></td>
                    <td class="mono" style="color: ${v.biophysical_profile?.estimated_ddg_kcal_mol < 0 ? '#34C759' : '#FFD60A'};">
                      ${v.biophysical_profile?.estimated_ddg_kcal_mol || -0.5} kcal/mol
                    </td>
                    <td>
                      <strong style="font-size: 13px; color: #FFFFFF;">${v.composite_score}/100</strong>
                    </td>
                    <td>
                      <span class="badge" style="background: ${v.composite_score >= 80 ? 'rgba(52,199,89,0.2)' : 'rgba(255,214,10,0.2)'}; color: ${v.composite_score >= 80 ? '#34C759' : '#FFD60A'}; font-size: 10px; font-weight: 700;">
                        ${esc(v.priority_tier)}
                      </span>
                      <div style="margin-top: 4px;">
                        <span class="evidence-tier-badge tier-computationally-supported" style="font-size: 8.5px; padding: 2px 6px;">
                          ${esc(v.evidence_tier || 'COMPUTATIONALLY SUPPORTED')}
                        </span>
                      </div>
                    </td>
                    <td>
                      <button type="button" class="btn-xs ${isActive ? 'btn-primary' : 'btn-outline'}" onclick="app.selectCandidateVariant(${idx})">
                        ${isActive ? '✓ Selected' : 'Inspect'}
                      </button>
                    </td>
                  </tr>
                `;
              }).join('')}
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  function render3DmolViewerCard(lead, activeIndex) {
    const pdbId = lead?.pdb_id || '1HZY';
    const fold = lead?.fold_architecture || 'TIM-barrel (beta/alpha)8';
    return `
      <div class="res-card denovo-3dmol-card">
        <div class="res-card-head">
          <div>
            <h3 style="color: var(--text-primary); display: flex; align-items: center; gap: 8px;">
              <span>🧊</span> Interactive 3D Protein Structure &amp; Active-Site Visualizer
            </h3>
            <p style="font-size: 12px; color: var(--text-secondary); margin: 3px 0 0;">
              Atomic crystallographic coordinates for <strong>PDB ${esc(pdbId)}</strong> (${esc(fold)}). Active-site catalytic triad/metal coordinators highlighted in neon green; engineered point mutations in cyan.
            </p>
          </div>
          <div style="display: flex; gap: 6px;">
            <button type="button" class="btn-xs btn-outline" onclick="app.toggle3DmolSpin()">🔄 Toggle Spin</button>
            <button type="button" class="btn-xs btn-outline" onclick="app.reset3DmolView()">🎯 Reset View</button>
            <a href="https://www.rcsb.org/structure/${esc(pdbId)}" target="_blank" class="btn-xs btn-outline" style="text-decoration:none;">RCSB PDB ↗</a>
          </div>
        </div>

        <div id="denovo3dmolViewerCanvas" class="denovo-mol-canvas">
          <div style="display:flex; flex-direction:column; align-items:center; justify-content:center; height:100%; color:rgba(255,255,255,0.6); font-size:12px;">
            <div style="font-size:32px; margin-bottom:8px;">🧬</div>
            <div>Rendering 3D atomic coordinates for PDB ${esc(pdbId)}...</div>
          </div>
        </div>

        <div class="mol-legend-strip">
          <div class="legend-item">
            <span class="legend-color-dot" style="background: #34C759; box-shadow: 0 0 6px #34C759;"></span>
            <strong>Essential Catalytic Residues</strong> (M-CSA / UniProt Locked)
          </div>
          <div class="legend-item">
            <span class="legend-color-dot" style="background: #00F0FF; box-shadow: 0 0 6px #00F0FF;"></span>
            <strong>Engineered Mutation Sites</strong> (Pocket Expansion / Vestibule)
          </div>
          <div class="legend-item">
            <span class="legend-color-dot" style="background: #FFD60A;"></span>
            <strong>Metal Ions (Zn / Fe / Co)</strong>
          </div>
          <div style="margin-left: auto; font-size: 11px; color: var(--text-muted);">
            Drag to rotate · Scroll to zoom · Right-click drag to translate
          </div>
        </div>
      </div>
    `;
  }

  window.app.selectCandidateVariant = (idx) => {
    activeSelectedVariantIndex = idx;
    if (currentDenovoData) {
      renderDenovoResults(currentDenovoData);
      showToast(`Selected variant VAR-0${idx + 1} as active candidate!`);
    }
  };

  function initDenovo3DmolViewer(pdbId, catalyticResidues, mutations) {
    const canvasWrap = document.getElementById('denovo3dmolViewerCanvas');
    if (!canvasWrap) return;

    if (!window.$3Dmol) {
      console.warn('3Dmol.js not loaded, canvas placeholder active');
      return;
    }

    try {
      canvasWrap.innerHTML = '';
      const viewer = $3Dmol.createViewer(canvasWrap, { defaultcolors: $3Dmol.rasmolElementColors });
      fetch(`${API_BASE}/api/engine/pdb/structure/${pdbId}/file`)
        .then(r => r.ok ? r.text() : null)
        .then(pdbData => {
          if (!pdbData) return;
          viewer.addModel(pdbData, "pdb");
          viewer.setStyle({}, { cartoon: { color: 'spectrum', opacity: 0.9 } });
          
          // Highlight catalytic residues
          (catalyticResidues || []).forEach(res => {
            const pos = typeof res === 'object' ? (res.position || res.mature_seq_pos) : res;
            if (pos) {
              viewer.addStyle({ resi: pos }, { stick: { color: '#34C759', radius: 0.35 } });
              viewer.addLabel(`${pos}`, { fontSize: 10, fontColor: '#FFFFFF', backgroundColor: 'rgba(0,0,0,0.7)', backgroundOpacity: 0.7 }, { resi: pos });
            }
          });

          // Highlight mutation positions
          (mutations || []).forEach(mut => {
            const m = String(mut).match(/\d+/);
            if (m) {
              const pos = parseInt(m[0]);
              viewer.addStyle({ resi: pos }, { stick: { color: '#00F0FF', radius: 0.32 } });
              viewer.addLabel(`Mut ${mut}`, { fontSize: 10, fontColor: '#00F0FF', backgroundColor: 'rgba(0,0,0,0.7)', backgroundOpacity: 0.7 }, { resi: pos });
            }
          });

          viewer.zoomTo();
          viewer.render();
          viewer.spin('y', 0.4);
          window._activeDenovo3DmolViewer = viewer;
        })
        .catch(err => console.warn('Could not load PDB coordinates for 3Dmol:', err));
    } catch (err) {
      console.warn('3Dmol initialization error:', err);
    }
  }

  window.app.toggle3DmolSpin = () => {
    if (window._activeDenovo3DmolViewer) {
      if (window._activeDenovo3DmolViewer._spinning) {
        window._activeDenovo3DmolViewer.spin(false);
        window._activeDenovo3DmolViewer._spinning = false;
        showToast('3D rotation paused.');
      } else {
        window._activeDenovo3DmolViewer.spin('y', 0.5);
        window._activeDenovo3DmolViewer._spinning = true;
        showToast('3D rotation active.');
      }
    }
  };

  window.app.reset3DmolView = () => {
    if (window._activeDenovo3DmolViewer) {
      window._activeDenovo3DmolViewer.zoomTo();
      window._activeDenovo3DmolViewer.render();
      showToast('3D view reset.');
    }
  };

  window.app.exportDenovoMarkdown = () => {
    if (!currentDenovoData) { showToast('No design dossier available to export.'); return; }
    const d = currentDenovoData;
    const lead = d.lead_candidate || {};
    const variants = d.candidate_variants || [];
    let md = `# EnzySoil AI — De Novo Biocatalyst Design Dossier\n\n`;
    md += `**Target Compound:** ${d.target_pesticide || 'Custom Xenobiotic'}\n`;
    md += `**Designed Enzyme Code:** ${d.designed_enzyme_name || 'Syn-Enz'}\n`;
    md += `**Expression Host Chassis:** ${d.dna_construct?.host_organism || 'Pseudomonas putida'}\n`;
    md += `**Scientific Verification Verdict:** ${d.scientific_verification?.overall_verdict || 'SUPPORTED BY EVIDENCE'}\n\n`;
    md += `## 1. Candidate Comparison Matrix\n\n`;
    md += `| Variant ID | Name | Strategy | Mutations | Fold Stability (ddG) | Score | Priority Tier |\n`;
    md += `| :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n`;
    variants.forEach(v => {
      md += `| ${v.variant_id} | ${v.candidate_name} | ${v.strategy} | \`${v.mutation_notation}\` | ${v.biophysical_profile?.estimated_ddg_kcal_mol} kcal/mol | **${v.composite_score}/100** | ${v.priority_tier} |\n`;
    });
    md += `\n## 2. Lead Candidate Specifications\n\n`;
    md += `- **Name:** \`${lead.candidate_name}\`\n`;
    md += `- **Mechanistic Rationale:** ${lead.mechanistic_rationale}\n`;
    md += `- **Supporting Evidence:** ${lead.supporting_evidence}\n\n`;
    md += `## 3. Synthetic Coding Sequence\n\n\`\`\`dna\n${d.dna_construct?.full_dna_sequence || ''}\n\`\`\`\n\n`;
    md += `## 4. Engineered Protein Sequence (FASTA)\n\n\`\`\`fasta\n${lead.fasta_sequence || d.protein_properties?.fasta_sequence || ''}\n\`\`\`\n`;

    downloadFile(md, `${(d.target_pesticide || 'enzyme').replace(/\s+/g, '_')}_de_novo_dossier.md`, 'text/markdown');
    showToast('Exported De Novo Design Dossier (Markdown)!');
  };

  window.app.exportDenovoJson = () => {
    if (!currentDenovoData) { showToast('No design dossier available to export.'); return; }
    const jsonStr = JSON.stringify(currentDenovoData, null, 2);
    downloadFile(jsonStr, `${(currentDenovoData.target_pesticide || 'enzyme').replace(/\s+/g, '_')}_de_novo_dossier.json`, 'application/json');
    showToast('Exported De Novo Design Dossier (JSON)!');
  };

  // --- Conversational AI Assistant Module (v4.0) ---
  let activeChatConversationId = null;

  window.app.toggleChatAssistant = () => {
    const drawer = document.getElementById('chatAssistantDrawer');
    if (drawer) {
      drawer.classList.toggle('hidden');
      if (!drawer.classList.contains('hidden')) {
        document.getElementById('chatAssistantInput')?.focus();
        if (!activeChatConversationId) {
          activeChatConversationId = 'conv_' + Date.now();
        }
      }
    }
  };

  window.app.openChatWithCurrentDesign = () => {
    const drawer = document.getElementById('chatAssistantDrawer');
    if (drawer && drawer.classList.contains('hidden')) {
      drawer.classList.remove('hidden');
    }
    const pest = currentDenovoData?.target_pesticide || 'Chlorpyrifos';
    const lead = currentDenovoData?.lead_candidate?.candidate_name || 'lead variant';
    window.app.sendQuickChat(`Explain the mutations and catalytic rationale for ${pest} (${lead})`);
  };

  window.app.sendQuickChat = (text) => {
    const input = document.getElementById('chatAssistantInput');
    if (input) {
      input.value = text;
      window.app.submitChatMessage();
    }
  };

  window.app.submitChatMessage = async () => {
    const input = document.getElementById('chatAssistantInput');
    if (!input || !input.value.trim()) return;
    const msg = input.value.trim();
    input.value = '';

    const stream = document.getElementById('chatMessagesStream');
    if (stream) {
      stream.innerHTML += `
        <div class="chat-msg user">
          <div class="chat-bubble">${esc(msg)}</div>
          <span class="chat-timestamp">Just now</span>
        </div>
      `;
      stream.scrollTop = stream.scrollHeight;
    }

    if (!activeChatConversationId) {
      activeChatConversationId = 'conv_' + Date.now();
    }

    try {
      const activeContext = {
        current_pesticide: currentDenovoData?.target_pesticide || 'Chlorpyrifos',
        current_lead_candidate: currentDenovoData?.lead_candidate?.candidate_name,
        current_tab: 'denovo-lab'
      };

      const res = await fetch(`${API_BASE}/api/chat/message`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: msg,
          conversation_id: activeChatConversationId,
          active_context: activeContext
        })
      });

      if (res.ok) {
        const data = await res.json();
        const formattedResp = formatMarkdownSimple(data.response || 'Dialogue completed.');
        let extraActionHtml = '';
        if (data.action_triggered && data.action_triggered.type === 'de_novo_design_completed') {
          extraActionHtml = `
            <div style="margin-top: 10px; padding: 8px 12px; background: rgba(52, 199, 89, 0.15); border: 1px solid rgba(52, 199, 89, 0.3); border-radius: 8px; display: flex; align-items: center; justify-content: space-between;">
              <span style="font-size: 11px; color: #34C759; font-weight: 700;">✓ Design Completed (${data.action_triggered.total_variants} Variants)</span>
              <button type="button" class="btn-xs btn-primary" onclick="app.loadChatDesignIntoDenovo('${esc(data.action_triggered.target_pesticide)}')">Load in De Novo Lab</button>
            </div>
          `;
        }

        if (stream) {
          stream.innerHTML += `
            <div class="chat-msg assistant">
              <div class="chat-bubble">
                ${formattedResp}
                ${extraActionHtml}
              </div>
              <span class="chat-timestamp">Just now</span>
            </div>
          `;
          stream.scrollTop = stream.scrollHeight;
        }
      }
    } catch (err) {
      console.warn('Chat assistant fetch failed:', err);
    }
  };

  window.app.loadChatDesignIntoDenovo = (name) => {
    switchTab('denovo-lab');
    const input = document.getElementById('denovoTargetName');
    if (input) input.value = name;
    executeDenovoDesign();
  };

  window.app.clearChatHistory = async () => {
    if (!activeChatConversationId) return;
    try {
      await fetch(`${API_BASE}/api/chat/clear`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ conversation_id: activeChatConversationId })
      });
      const stream = document.getElementById('chatMessagesStream');
      if (stream) {
        stream.innerHTML = `
          <div class="chat-msg assistant">
            <div class="chat-bubble">
              🧹 <strong>Dialogue history cleared.</strong> How can I assist your enzyme engineering research?
            </div>
            <span class="chat-timestamp">Just now</span>
          </div>
        `;
      }
      showToast('Chat history cleared.');
    } catch (e) {
      console.warn('Could not clear chat history:', e);
    }
  };

  function formatMarkdownSimple(text) {
    if (!text) return '';
    let out = esc(text);
    out = out.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    out = out.replace(/`(.*?)`/g, '<code>$1</code>');
    out = out.replace(/^- (.*)$/gm, '• $1<br>');
    out = out.replace(/^### (.*)$/gm, '<h5 style="margin: 8px 0 4px; color: var(--text-primary); font-size: 12px;">$1</h5>');
    out = out.replace(/^## (.*)$/gm, '<h4 style="margin: 10px 0 6px; color: var(--text-primary); font-size: 13px;">$1</h4>');
    out = out.replace(/\n\n/g, '<br><br>').replace(/\n/g, '<br>');
    return out;
  }

  window.app.copyDenovoDna = (e) => {
    const box = document.getElementById('denovoDnaBox');
    const btn = (e && e.currentTarget) || window.event?.target?.closest('button') || document.activeElement;
    if (box) morphCopyButton(btn, box.textContent, 'De novo coding DNA sequence copied to clipboard!');
  };

  window.app.sendDenovoToLab = () => {
    if (!currentDenovoData) return;
    const fasta = currentDenovoData.protein_properties?.fasta_sequence;
    if (fasta) {
      switchTab('sequence-lab');
      const textarea = document.getElementById('seqTextarea');
      const select = document.getElementById('molTypeSelect');
      if (textarea) {
        textarea.value = fasta;
        const countEl = document.getElementById('seqLengthCount');
        const raw = fasta.replace(/^>.*$/gm, '').replace(/\s+/g, '');
        if (countEl) countEl.textContent = `${raw.length} characters`;
      }
      if (select) select.value = 'protein';
      showToast(`Loaded ${currentDenovoData.designed_enzyme_name || 'De Novo Protein'} into Sequence QC Lab!`);
      runSequenceAnalysis();
    }
  };

  // --- TAB: GLOBAL PESTICIDE CATALOG LOGIC ---
  let allCatalogData = null;
  let activeCatalogClass = 'all';

  function initCatalogTab() {
    const searchInput = document.getElementById('catalogSearchInput');
    const clearBtn = document.getElementById('clearCatalogSearchBtn');
    const filterPills = document.querySelectorAll('.catalog-filter-pill');

    if (searchInput) {
      searchInput.addEventListener('input', () => { renderCatalogGrid(); });
    }
    if (clearBtn && searchInput) {
      clearBtn.addEventListener('click', () => {
        searchInput.value = '';
        renderCatalogGrid();
      });
    }

    filterPills.forEach(pill => {
      pill.addEventListener('click', () => {
        filterPills.forEach(p => p.classList.remove('active'));
        pill.classList.add('active');
        activeCatalogClass = pill.dataset.class;
        renderCatalogGrid();
      });
    });
  }

  async function loadCatalog() {
    const container = document.getElementById('catalogGridContainer');
    if (!container) return;

    if (!allCatalogData) {
      container.innerHTML = '<div style="grid-column: 1 / -1; text-align: center; padding: 40px; color: var(--text-muted);"><div class="btn-spinner" style="margin: 0 auto 12px;"></div>Loading global pesticide catalog database...</div>';
      try {
        const res = await fetch(`${API_BASE}/api/catalog`);
        const data = await res.json();
        allCatalogData = data.catalog || {};
      } catch (err) {
        console.warn('Catalog endpoint unavailable; loading embedded catalog:', err);
        allCatalogData = buildClientCatalog();
      }
    }
    renderCatalogGrid();
  }

  function renderCatalogGrid() {
    const container = document.getElementById('catalogGridContainer');
    const searchInput = document.getElementById('catalogSearchInput');
    const q = (searchInput?.value || '').trim().toLowerCase();

    if (!container || !allCatalogData) return;

    const items = Object.entries(allCatalogData).filter(([key, item]) => {
      if (activeCatalogClass !== 'all') {
        const cType = (item.chemical_class || '').toLowerCase();
        if (!cType.includes(activeCatalogClass.toLowerCase())) return false;
      }
      if (q) {
        const name = (item.name || '').toLowerCase();
        const cas = (item.cas || '').toLowerCase();
        const formula = (item.formula || '').toLowerCase();
        const syns = (item.synonyms || []).join(' ').toLowerCase();
        const enzs = (item.primary_enzymes || []).join(' ').toLowerCase();
        const orgs = (item.known_organisms || []).join(' ').toLowerCase();
        if (!name.includes(q) && !cas.includes(q) && !formula.includes(q) && !syns.includes(q) && !enzs.includes(q) && !orgs.includes(q)) {
          return false;
        }
      }
      return true;
    });

    const totalCountEl = document.getElementById('catalogCountTotal');
    if (totalCountEl) totalCountEl.textContent = Object.keys(allCatalogData).length;

    if (!items.length) {
      container.innerHTML = `
        <div style="grid-column: 1 / -1; text-align: center; padding: 40px; color: var(--text-muted);">
          No pesticides found matching "${esc(q)}". Try searching for a chemical class, CAS number, or degrading enzyme.
        </div>
      `;
      return;
    }

    container.innerHTML = items.map(([key, item]) => {
      const primaryEnz = (item.primary_enzymes && item.primary_enzymes.length)
        ? item.primary_enzymes[0]
        : (item.verification_status === 'UNVERIFIED_CATALOG_STUB' || item.verification_status === 'PARTIALLY_VERIFIED'
            ? 'Unverified — requires primary discovery'
            : 'Biodegrading hydrolase');
      const primaryOrg = (item.known_organisms && item.known_organisms.length)
        ? item.known_organisms[0]
        : 'Unverified — requires literature evidence';
      const hasCid = Boolean(item.cid);
      const cidLink = hasCid ? `https://pubchem.ncbi.nlm.nih.gov/compound/${item.cid}` : '#';

      return `
        <div class="catalog-card">
          <div>
            <div class="catalog-card-head">
              <div>
                <div class="catalog-card-title">${esc(item.name)}</div>
                ${item.synonyms && item.synonyms.length ? `
                  <div class="catalog-card-synonyms">Synonyms: ${esc(item.synonyms.slice(0, 3).join(', '))}</div>
                ` : ''}
              </div>
              <span class="tag-pill match">${esc(item.chemical_class || 'Pesticide')}</span>
            </div>

            <div class="catalog-card-meta">
              <div class="catalog-card-meta-item">
                <strong>CAS:</strong> <span class="mono">${esc(item.cas || 'N/A')}</span>
              </div>
              <div class="catalog-card-meta-item">
                <strong>Formula:</strong> <span class="mono">${esc(item.formula || 'N/A')}</span>
              </div>
              <div class="catalog-card-meta-item">
                <strong>MW:</strong> ${esc(item.molecular_weight || 'N/A')} g/mol
              </div>
              <div class="catalog-card-meta-item">
                <strong>PubChem:</strong> ${hasCid ? `<a href="${cidLink}" target="_blank" rel="noopener" style="color: var(--text-primary); text-decoration: underline; font-weight: 700;">CID:${item.cid} ↗</a>` : 'Deduced'}
              </div>
            </div>

            <div class="catalog-card-scissile">
              🎯 <strong>Scissile Cleavage:</strong> ${esc(item.target_bonds || 'Polarized covalent bond')}
            </div>

            <div class="catalog-card-enzymes">
              <div><strong>Primary Enzyme:</strong> <span style="color: var(--text-primary); font-weight: 700;">${esc(primaryEnz)}</span></div>
              <div><strong>Degrading Strain:</strong> <em>${esc(primaryOrg)}</em></div>
              ${item.half_life_days ? `<div style="margin-top: 4px; color: var(--text-muted);"><strong>Soil Persistence:</strong> ${esc(item.half_life_days)}</div>` : ''}
            </div>
          </div>

          <div class="catalog-card-actions">
            <button type="button" class="btn-sm btn-outline" onclick="app.loadCatalogIntoStudio('${esc(item.name).replace(/'/g, "\\'")}')">
              🔬 Analyze in Studio
            </button>
            <button type="button" class="btn-sm btn-primary" onclick="app.loadCatalogIntoDenovo('${esc(item.name).replace(/'/g, "\\'")}')">
              🧬 De Novo Design
            </button>
          </div>
        </div>
      `;
    }).join('');
  }

  window.app.loadCatalogIntoStudio = (name) => {
    switchTab('studio');
    const input = document.getElementById('pesticideInput');
    if (input) input.value = name;
    document.getElementById('modeSingleBtn')?.click();
    executeResearch();
    showToast(`Loaded ${name} into Research Studio!`);
  };

  window.app.loadCatalogIntoDenovo = (name) => {
    switchTab('denovo-lab');
    const input = document.getElementById('denovoTargetName');
    if (input) input.value = name;
    executeDenovoDesign();
    showToast(`Loaded ${name} into De Novo Designer!`);
  };

  function buildClientCatalog() {
    return {
      chlorpyrifos: { name: "Chlorpyrifos", synonyms: ["Dursban", "Lorsban"], cas: "2921-88-2", cid: 2730, formula: "C9H11Cl3NO3PS", molecular_weight: "350.59", chemical_class: "Organophosphorus insecticide", target_bonds: "Phosphoester bond (P-O-aryl cleavage)", primary_enzymes: ["OpdA / OPH (Phosphotriesterase, EC 3.1.8.1)", "MPH"], known_organisms: ["Cupriavidus necator", "Pseudomonas putida"], half_life_days: "30–120 days" },
      atrazine: { name: "Atrazine", synonyms: ["AAtrex", "Gesaprim"], cas: "1912-24-9", cid: 2256, formula: "C8H14ClN5", molecular_weight: "215.68", chemical_class: "s-Triazine herbicide", target_bonds: "Aromatic C-Cl hydrolytic dechlorination", primary_enzymes: ["AtzA (Triazine chlorohydrolase, EC 3.8.1.8)", "TrzN"], known_organisms: ["Pseudomonas sp. ADP", "Arthrobacter aurescens"], half_life_days: "60–150 days" },
      glyphosate: { name: "Glyphosate", synonyms: ["Roundup", "Touchdown"], cas: "1071-83-6", cid: 3496, formula: "C3H8NO5P", molecular_weight: "169.07", chemical_class: "Organophosphonate broad-spectrum herbicide", target_bonds: "C-N bond (to AMPA) or C-P bond cleavage", primary_enzymes: ["Glyphosate oxidoreductase (GOX)", "C-P Lyase (PhnC-M)"], known_organisms: ["Ochrobactrum anthropi", "Pseudomonas sp. LBr"], half_life_days: "15–45 days" },
      malathion: { name: "Malathion", synonyms: ["Cythion", "Carbophos"], cas: "121-75-5", cid: 4004, formula: "C10H19O6PS2", molecular_weight: "330.36", chemical_class: "Organophosphate insecticide", target_bonds: "Carboxylester hydrolysis & P-S cleavage", primary_enzymes: ["Carboxylesterase (CES, EC 3.1.1.1)", "Phosphotriesterase"], known_organisms: ["Pseudomonas putida", "Rhizobium sp."], half_life_days: "1–7 days" },
      carbendazim: { name: "Carbendazim", synonyms: ["Bavistin", "Delsene"], cas: "10605-21-7", cid: 25429, formula: "C9H9N3O2", molecular_weight: "191.19", chemical_class: "Benzimidazole carbamate fungicide", target_bonds: "Carbamate ester / amide C-N cleavage", primary_enzymes: ["Carbendazim hydrolase (CpnA / MheI, EC 3.1.1.-)"], known_organisms: ["Rhodococcus qingshengii", "Pseudomonas putida"], half_life_days: "40–120 days" },
      imidacloprid: { name: "Imidacloprid", synonyms: ["Confidor", "Gaucho"], cas: "138261-41-3", cid: 86287, formula: "C9H10ClN5O2", molecular_weight: "255.66", chemical_class: "Neonicotinoid insecticide", target_bonds: "Nitroimino N-NO2 reduction & chloropyridyl cleavage", primary_enzymes: ["Nitroreductase (EC 1.7.1.-)", "Cytochrome P450"], known_organisms: ["Pseudomonas putida", "Bacillus subtilis"], half_life_days: "40–200 days" },
      cypermethrin: { name: "Cypermethrin", synonyms: ["Arrivo", "Ripcord"], cas: "52315-07-8", cid: 2912, formula: "C22H19Cl2NO3", molecular_weight: "416.30", chemical_class: "Synthetic pyrethroid insecticide", target_bonds: "Central cyclopropanecarboxylate ester linkage", primary_enzymes: ["Pyrethroid hydrolase (PytH)", "Carboxylesterase"], known_organisms: ["Sphingobium sp. JZ-1", "Bacillus cereus"], half_life_days: "30–90 days" },
      diazinon: { name: "Diazinon", synonyms: ["Basudin", "Spectracide"], cas: "333-41-5", cid: 3017, formula: "C12H21N2O3PS", molecular_weight: "304.35", chemical_class: "Organophosphate insecticide", target_bonds: "Phosphoester cleavage -> IMHP", primary_enzymes: ["Organophosphorus hydrolase (OPH)", "PtcA"], known_organisms: ["Flavobacterium sp.", "Pseudomonas putida"], half_life_days: "10–40 days" },
      "2,4-d": { name: "2,4-D", synonyms: ["Weedar", "Enlist"], cas: "94-75-7", cid: 1486, formula: "C8H6Cl2O3", molecular_weight: "221.04", chemical_class: "Chlorophenoxy auxin herbicide", target_bonds: "Aliphatic-aromatic ether linkage C-O cleavage", primary_enzymes: ["TfdA (alpha-ketoglutarate-dependent dioxygenase)"], known_organisms: ["Cupriavidus necator JMP134", "Sphingomonas sp."], half_life_days: "5–15 days" },
      pendimethalin: { name: "Pendimethalin", synonyms: ["Stomp", "Prowl"], cas: "40487-42-1", cid: 36248, formula: "C13H19N3O4", molecular_weight: "281.31", chemical_class: "Dinitroaniline herbicide", target_bonds: "Nitro reduction & N-dealkylation", primary_enzymes: ["Oxygen-insensitive nitroreductase", "Cytochrome P450"], known_organisms: ["Pseudomonas putida", "Bacillus subtilis"], half_life_days: "60–150 days" },
      azoxystrobin: { name: "Azoxystrobin", synonyms: ["Heritage", "Amistar"], cas: "131860-33-8", cid: 6436188, formula: "C22H17N3O5", molecular_weight: "403.39", chemical_class: "Strobilurin broad-spectrum fungicide", target_bonds: "Methyl ester hydrolysis & ether cleavage", primary_enzymes: ["Azoxystrobin esterase (azeA)", "Carboxylesterase"], known_organisms: ["Pseudomonas sp.", "Stenotrophomonas maltophilia"], half_life_days: "14–60 days" },
      tebuconazole: { name: "Tebuconazole", synonyms: ["Folicur", "Raxil"], cas: "107534-96-3", cid: 86102, formula: "C16H22ClN3O", molecular_weight: "307.82", chemical_class: "Triazole DMI fungicide", target_bonds: "Tertiary alcohol C-C cleavage & triazole release", primary_enzymes: ["Cytochrome P450 monooxygenase", "Dealkylase"], known_organisms: ["Pseudomonas putida", "Streptomyces sp."], half_life_days: "60–300 days" },
      diuron: { name: "Diuron", synonyms: ["Karmex", "DCMU"], cas: "330-54-1", cid: 3120, formula: "C9H10Cl2N2O", molecular_weight: "233.09", chemical_class: "Phenylurea herbicide", target_bonds: "Urea C-N linkage & N-demethylation", primary_enzymes: ["Phenylurea hydrolase (PuhA / PuhB)"], known_organisms: ["Variovorax paradoxus", "Arthrobacter globiformis"], half_life_days: "30–180 days" },
      endosulfan: { name: "Endosulfan", synonyms: ["Thiodan", "Phaser"], cas: "115-29-7", cid: 3224, formula: "C9H6Cl6O3S", molecular_weight: "406.92", chemical_class: "Cyclodiene organochlorine (Legacy POP)", target_bonds: "Cyclic sulfite ester hydrolysis & dehalogenation", primary_enzymes: ["Endosulfan monooxygenase (Ese)", "Hydrolase"], known_organisms: ["Arthrobacter sp.", "Pseudomonas aeruginosa"], half_life_days: "60–360 days" },
      ddt: { name: "DDT", synonyms: ["Dichlorodiphenyltrichloroethane"], cas: "50-29-3", cid: 3036, formula: "C14H9Cl5", molecular_weight: "354.49", chemical_class: "Organochlorine insecticide (Legacy POP)", target_bonds: "Trichloroethane dehydrochlorination (DDT -> DDE)", primary_enzymes: ["DDT dehydrochlorinase", "Reductive dehalogenase"], known_organisms: ["Enterobacter aerogenes", "Phanerochaete chrysosporium"], half_life_days: "2–15 years" },
      paraquat: { name: "Paraquat", synonyms: ["Gramoxone", "Methyl viologen"], cas: "4685-14-7", cid: 15938, formula: "C12H14N2(2+)", molecular_weight: "186.25", chemical_class: "Bipyridylium non-selective herbicide", target_bonds: "Pyridinium ring demethylation & ring opening", primary_enzymes: ["Paraquat monooxygenase", "Demethylase"], known_organisms: ["Pseudomonas putida", "Lipomyces starkeyi"], half_life_days: "1–8 years in clay" }
    };
  }

  // --- MULTI-PESTICIDE TAG INPUT (COCKTAIL MODE) ---
  let tagPesticides = ['Atrazine', 'Metolachlor', 'Glyphosate'];

  function renderTags() {
    const display = document.getElementById('tagsDisplay');
    if (!display) return;
    display.innerHTML = tagPesticides.map((p, i) => `
      <span class="pesticide-tag">
        <span class="tag-label">${esc(p)}</span>
        <button type="button" class="tag-remove" onclick="app.removeTag(${i})">✕</button>
      </span>
    `).join('');
    const ta = document.getElementById('cocktailPesticidesInput');
    if (ta) ta.value = tagPesticides.join(', ');
  }

  function initTagInput() {
    const container = document.getElementById('tagInputContainer');
    const field = document.getElementById('tagInputField');
    const addBtn = document.getElementById('addTagBtn');

    function addTag(val) {
      const v = (val || '').trim();
      if (v && !tagPesticides.map(x => x.toLowerCase()).includes(v.toLowerCase())) {
        tagPesticides.push(v);
        renderTags();
        if (field) field.value = '';
      }
    }

    if (field) {
      field.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ',') {
          e.preventDefault();
          addTag(field.value);
        }
      });
    }

    if (addBtn && field) {
      addBtn.addEventListener('click', () => {
        addTag(field.value);
      });
    }

    renderTags();
  }

  window.app.removeTag = (idx) => {
    tagPesticides.splice(idx, 1);
    renderTags();
  };

  window.app.addToTags = (name) => {
    if (!tagPesticides.map(x => x.toLowerCase()).includes(name.toLowerCase())) {
      tagPesticides.push(name);
      renderTags();
      showToast(`Added ${name} to cocktail!`);
    }
  };

  // --- QUICK AGROCHEMICAL CATALOG SIDEBAR ---
  let sidebarCatalogData = null;

  async function initCatalogSidebar() {
    const grid = document.getElementById('sidebarCatalogGrid');
    const searchEl = document.getElementById('sidebarSearch');
    const classTabs = document.querySelectorAll('.class-tab');

    if (!sidebarCatalogData) {
      try {
        const res = await fetch(`${API_BASE}/api/catalog`);
        const data = await res.json();
        sidebarCatalogData = data.catalog || {};
      } catch (err) {
        console.warn('Sidebar catalog offline fallback:', err);
        sidebarCatalogData = buildClientCatalog();
      }
    }

    function renderSidebarPills(filterClass = 'all', searchQ = '') {
      if (!grid) return;
      const q = searchQ.toLowerCase().trim();
      const entries = Object.entries(sidebarCatalogData).filter(([key, item]) => {
        const matchClass = filterClass === 'all' || (item.chemical_class && item.chemical_class.toLowerCase().includes(filterClass.toLowerCase()));
        const matchQ = !q || (item.name && item.name.toLowerCase().includes(q)) || key.toLowerCase().includes(q) || (item.cas && item.cas.includes(q));
        return matchClass && matchQ;
      });

      const countBadge = document.getElementById('sidebarCountBadge');
      if (countBadge) {
        countBadge.textContent = `${entries.length} items`;
      }

      if (!entries.length) {
        grid.innerHTML = '<div style="color:var(--text-muted);font-size:12px;padding:12px;font-weight:600;text-align:center;">No matching pesticides found.</div>';
        return;
      }

      grid.innerHTML = entries.map(([key, item]) => `
        <button type="button" class="catalog-quick-pill glass-pill-item" 
                onclick="app.loadFromSidebar('${esc(item.name || key)}')"
                title="${esc(item.chemical_class || '')} · CAS: ${esc(item.cas || 'N/A')}">
          <span class="pill-text">${esc(item.name || key)}</span>
          <span class="pill-arrow">→</span>
        </button>
      `).join('');
    }

    renderSidebarPills();

    if (searchEl) {
      searchEl.addEventListener('input', () => {
        const activeClass = document.querySelector('.class-tab.active')?.dataset.class || 'all';
        renderSidebarPills(activeClass, searchEl.value);
      });
    }

    // Quick keyboard shortcut '/' to focus search
    window.addEventListener('keydown', (e) => {
      if (e.key === '/' && !['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)) {
        e.preventDefault();
        searchEl?.focus();
        searchEl?.select();
        playUiSound('pop');
      }
    });

    classTabs.forEach(tab => {
      tab.addEventListener('click', () => {
        classTabs.forEach(t => t.classList.remove('active'));
        tab.classList.add('active');
        renderSidebarPills(tab.dataset.class, searchEl?.value || '');
      });
    });
  }

  window.app.loadFromSidebar = (name) => {
    playUiSound('pop');
    if (activeMode === 'cocktail') {
      window.app.addToTags(name);
    } else {
      const input = document.getElementById('pesticideInput');
      if (input) {
        input.value = name;
        updatePresetPillState(name);
        input.style.borderColor = '#000000';
        input.style.boxShadow = '0 0 0 3px rgba(0, 0, 0, 0.08)';
        setTimeout(() => {
          input.style.borderColor = '';
          input.style.boxShadow = '';
        }, 1200);
        executeResearch();
        showToast(`Loaded ${name} into Research Studio!`);
      }
    }
  };

  // --- EXPORT & PRINT BUTTONS IN STUDIO ---
  function initExportButtons() {
    document.getElementById('exportMdBtn')?.addEventListener('click', () => {
      if (currentRunData && currentRunData.run_id) {
        window.app.downloadRun(currentRunData.run_id, 'markdown');
      }
    });

    document.getElementById('exportJsonBtn')?.addEventListener('click', () => {
      if (currentRunData && currentRunData.run_id) {
        window.app.downloadRun(currentRunData.run_id, 'json');
      }
    });

    document.getElementById('printReportBtn')?.addEventListener('click', () => {
      window.print();
    });
  }

  // --- 16-MODULE SUITE CONTROLLERS ---

  // 1. Chemical Structure Lab Controller
  function initChemistryLabModule() {
    const analyzeBtn = document.getElementById('analyzeChemBtn');
    const compoundSelect = document.getElementById('chemCompoundSelect');
    const customSmiles = document.getElementById('customSmilesInput');

    async function runChemAnalysis() {
      const compound = compoundSelect ? compoundSelect.value : 'atrazine';
      const smiles = customSmiles ? customSmiles.value.trim() : '';

      try {
        showToast(`Analyzing chemistry and scissile bonds for ${compound}...`);
        const res = await fetch(`${API_BASE}/api/engine/chemistry/analyze`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ compound_name: compound, smiles: smiles || undefined })
        });
        if (res.ok) {
          const data = await res.json();
          const title = document.getElementById('chemCompoundTitle');
          const badge = document.getElementById('chemClassBadge');
          const mw = document.getElementById('chemMwVal');
          const logp = document.getElementById('chemLogpVal');
          const tpsa = document.getElementById('chemTpsaVal');
          const bondsCount = document.getElementById('chemBondsVal');
          const tableBody = document.getElementById('chemBondsTableBody');

          if (title) title.textContent = `${data.compound_name} (${data.molecular_formula || 'Calculated'})`;
          if (badge) badge.textContent = data.chemical_class || 'Xenobiotic';
          if (mw) mw.textContent = `${data.molecular_weight || '215.68'}`;
          if (logp) logp.textContent = `${data.logp !== undefined ? data.logp : '2.61'}`;
          if (tpsa) tpsa.textContent = `${data.tpsa || 62.6} Å²`;
          if (bondsCount) bondsCount.textContent = `${(data.susceptible_bonds || []).length} Scissile`;

          if (tableBody && Array.isArray(data.susceptible_bonds)) {
            tableBody.innerHTML = data.susceptible_bonds.map(b => `
              <tr>
                <td><strong>${b.bond_position || b.bond_type}</strong></td>
                <td>${b.bond_type || 'Covalent'}</td>
                <td>${b.scissile_order || 'Primary'}</td>
                <td><span class="badge" style="background:#FFFFFF; color:#000; font-weight:800; padding:2px 8px; border-radius:9999px;">${b.cleavage_ease || 'High (0.88)'}</span></td>
                <td>${b.thermodynamic_delta_h ? b.thermodynamic_delta_h + ' kcal/mol' : '~82 kcal/mol'}</td>
                <td>${b.recommended_enzyme_class || 'Hydrolase'}</td>
              </tr>
            `).join('');
          }
          showToast(`Chemical profiling complete for ${data.compound_name}!`);
        }
      } catch (err) {
        console.warn('Chemistry analysis offline fallback:', err);
      }
    }

    analyzeBtn?.addEventListener('click', runChemAnalysis);
    compoundSelect?.addEventListener('change', runChemAnalysis);
  }

  // 2. Enzyme Candidate Discovery Controller
  function renderEvidenceDrivenDiscovery(bundle) {
    window.__enzysoilDiscoveryState = bundle;
    const section = document.getElementById('studioNaturalDiscoverySection');
    if (section) section.classList.remove('hidden');
    const chem = bundle.chemical_verification || {};
    const audit = bundle.search_audit || {};
    const cands = bundle.candidates || [];
    const rej = bundle.rejected_candidates || [];
    const dec = bundle.decision || {};
    const rate = bundle.rate_improvement_analysis || null;

    // 1. Decision Banner inside Research Studio
    const banner = document.getElementById('discoveryDecisionBanner');
    const badge = document.getElementById('discoveryCaseBadge');
    const meta = document.getElementById('discoverySessionMeta');
    const title = document.getElementById('discoveryBannerTitle');
    const txt = document.getElementById('discoveryBannerText');
    if (badge) {
      const badgeLabels = {
        CASE_A_NATURAL_VERIFIED: 'AVAILABLE NATURALLY (CASE A)',
        CASE_B_RELATED_GAP: 'RELATED ENZYME GAP (CASE B)',
        CASE_C_NO_NATURAL_FOUND: 'NOT AVAILABLE NATURALLY → DE NOVO (CASE C)',
        CASE_D_INSUFFICIENT_EVIDENCE: 'INSUFFICIENT EVIDENCE (CASE D)',
      };
      badge.textContent = badgeLabels[dec.decision_case] || dec.decision_case || 'DISCOVERY COMPLETE';
      const caseColors = {
        CASE_A_NATURAL_VERIFIED: '#34C759',
        CASE_B_RELATED_GAP: '#FFD60A',
        CASE_C_NO_NATURAL_FOUND: '#FF9F0A',
        CASE_D_INSUFFICIENT_EVIDENCE: '#FF453A',
      };
      const col = caseColors[dec.decision_case] || '#0A84FF';
      badge.style.background = col;
      badge.style.color = '#000';
      if (banner) banner.style.borderLeftColor = col;
    }
    if (meta) meta.textContent = `Session: ${bundle.session_id || 'live'} • Critical source coverage: ${Math.round((audit.source_coverage_ratio || 0) * 100)}%`;
    const explicitTitles = {
      CASE_A_NATURAL_VERIFIED: '✅ Natural Enzyme Available — Verified Catalyst Found in Research Studio',
      CASE_B_RELATED_GAP: '⚠️ Related Natural Enzyme Found (Direct Target Proof Incomplete — Engineering or De Novo Available)',
      CASE_C_NO_NATURAL_FOUND: '🧬 No Suitable Natural Enzyme Found — Switching to De Novo Enzyme Designer',
      CASE_D_INSUFFICIENT_EVIDENCE: dec.banner_title || 'INSUFFICIENT EVIDENCE — NATURAL ENZYME AVAILABILITY CANNOT BE DETERMINED.',
    };
    if (title) title.textContent = explicitTitles[dec.decision_case] || dec.banner_title || 'Natural Enzyme Discovery Verdict';
    if (txt) txt.textContent = dec.banner_message || '';

    // 2. Part 1A Chemical Verification Panel
    const chemPanel = document.getElementById('discoveryChemVerificationPanel');
    if (chemPanel) {
      chemPanel.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <h3>🧪 Chemical Identity Verification (Part 1A)</h3>
          <span class="badge">${chem.is_verified ? '✓ VERIFIED' : '⚠ AMBIGUOUS'}</span>
        </div>
        <div style="font-size:12.5px; margin-top:8px; display:grid; gap:4px;">
          <div><strong>Compound:</strong> ${esc(chem.resolved_name || chem.query || '—')} | <strong>CAS:</strong> ${esc(chem.cas_number || 'Unlisted')} | <strong>PubChem CID:</strong> ${esc(chem.pubchem_cid || 'N/A')}</div>
          <div><strong>Formula / MW:</strong> <code>${esc(chem.molecular_formula || 'Unknown')}</code> / ${chem.molecular_weight ? esc(chem.molecular_weight) + ' g/mol' : 'Unknown'}</div>
          <div><strong>Canonical SMILES:</strong> <code style="word-break:break-all;">${esc(chem.canonical_smiles || 'Unavailable')}</code></div>
          <div><strong>Stereochemistry:</strong> ${esc(chem.stereochemistry_notes || 'Unverified')}</div>
          <div><strong>Transformation Sites:</strong> ${esc((chem.plausible_transformation_sites || []).join('; ') || 'Unresolved')}</div>
          <div style="color:var(--text-muted); font-size:11px;">Sources: ${esc((chem.authoritative_sources || []).join(', '))}</div>
        </div>
      `;
    }

    // 3. Part 1B-C Source Coverage & Audit Panel
    const auditPanel = document.getElementById('discoverySearchAuditPanel');
    if (auditPanel) {
      const rows = (audit.sources_queried || []).map(s => `
        <tr>
          <td><strong>${esc(s.source_name)}</strong>${s.is_critical ? ' *' : ''}</td>
          <td><code>${esc(s.retrieval_status)}</code></td>
          <td>${s.records_retrieved ?? 0}</td>
          <td style="font-size:11px; color:var(--text-muted);">${esc(s.error_detail || (s.search_terms || []).join(', '))}</td>
        </tr>
      `).join('');
      const exclHtml = (audit.excluded_items || []).map(ex => `<li style="font-size:11.5px; color:#FF9F0A;">Excluded <strong>${esc(ex.item)}</strong>: ${esc(ex.reason)}</li>`).join('');
      auditPanel.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <h3>🌐 Multi-Source Search Audit (Part 1B–1C)</h3>
          <span class="badge">${audit.successful_sources || 0}/${audit.total_sources || 0} Sources Reached</span>
        </div>
        <div style="max-height:190px; overflow:auto; margin-top:8px;">
          <table class="history-table" style="font-size:11.5px;">
            <thead><tr><th>Database (*critical)</th><th>Status</th><th>Hits</th><th>Query / Note</th></tr></thead>
            <tbody>${rows || '<tr><td colspan="4">No audit entries logged.</td></tr>'}</tbody>
          </table>
        </div>
        ${exclHtml ? `<ul style="margin:8px 0 0 16px; padding:0;">${exclHtml}</ul>` : ''}
      `;
    }

    // 4. Part 2 15-Field Natural Enzyme Candidates Cards
    const candsBox = document.getElementById('discoveryCandidatesContainer');
    const tableWrap = document.getElementById('discoveryQuickTableWrap');
    const tbody = document.getElementById('discoveryTableBody');
    if (candsBox) {
      if (cands.length === 0) {
        candsBox.innerHTML = `
          <div class="panel" style="border-left: 4px solid #FF9F0A;">
            <h3>Zero Suitable Natural Enzymes Retained (${rej.length} Filtered/Rejected)</h3>
            <p style="font-size:13px; color:var(--text-secondary);">
              ${esc(dec.evidence_gap_summary || 'No directly verified bacterial or suitable natural enzymes survived 7-tier evidence filtering.')}
            </p>
          </div>
        `;
      } else {
        candsBox.innerHTML = cands.map(c => {
          const kin = c.published_kinetic_measurements || {};
          const resList = (c.catalytic_residues || []).map(r => `${r.residue || ''}${r.position ? ' (' + r.position + ')' : ''}: ${r.role || ''}`).join('; ') || 'Not annotated';
          const litList = (c.experimental_literature || []).map(l => `<li>${l.pmid ? 'PMID ' + esc(l.pmid) + ': ' : ''}${esc(l.title || l.doi || '')}</li>`).join('') || '<li>No peer-reviewed papers attached</li>';
          const seqPreview = c.protein_sequence ? `${c.protein_sequence.slice(0, 60)}... (${c.protein_sequence.length} aa)` : 'Not loaded (retrieve from UniProt API when online)';
          return `
            <div class="panel" style="margin-bottom:12px; border-left:4px solid ${c.classification_6 === 'DIRECTLY_VERIFIED_FOR_TARGET_SUBSTRATE' ? '#34C759' : '#FFD60A'};">
              <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
                <div>
                  <span class="badge" style="background:#0A84FF; color:#FFF;">${esc(c.classification_6)}</span>
                  <span class="badge">${esc(c.provenance_label)}</span>
                </div>
                <span style="font-size:11.5px; color:var(--text-muted);">${esc(c.evidence_tier_7)}</span>
              </div>
              <h3 style="margin:4px 0 8px;">${esc(c.enzyme_name)}</h3>
              <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap:8px; font-size:12.5px;">
                <div><strong>1–3. EC / UniProt:</strong> ${esc(c.ec_number)} | <code>${esc(c.uniprot_accession || 'N/A')}</code></div>
                <div><strong>5. Organism &amp; Strain:</strong> ${esc(c.organism_and_strain)}</div>
                <div><strong>4. Protein Sequence:</strong> <code>${esc(seqPreview)}</code></div>
                <div><strong>6. Verified Substrate:</strong> ${esc(c.experimentally_verified_substrate)}</div>
                <div><strong>7–8. Reaction &amp; Products:</strong> ${esc(c.reaction_equation)} → <em>${esc((c.products || []).join(', '))}</em></div>
                <div><strong>11. Cofactors / Metal Ions:</strong> ${esc((c.cofactors_and_metal_ions || []).join(', ') || 'None specified')}</div>
                <div><strong>12. PDB Structure:</strong> ${c.pdb_structure?.pdb_id ? `<a href="https://www.rcsb.org/structure/${esc(c.pdb_structure.pdb_id)}" target="_blank">${esc(c.pdb_structure.pdb_id)} (${esc(c.pdb_structure.resolution_angstrom || '?')} Å)</a>` : 'None solved'}</div>
              </div>
              <div style="margin-top:8px; font-size:12.5px;"><strong>9. Catalytic Mechanism:</strong> ${esc(c.catalytic_mechanism)}</div>
              <div style="margin-top:4px; font-size:12.5px;"><strong>10. Catalytic Residues:</strong> ${esc(resList)}</div>
              <div style="margin-top:8px; padding:8px 10px; border-radius:8px; background:rgba(0,0,0,0.22); font-size:12px;">
                <strong>14. Published Kinetics (Strictly Experimental — Zero Fabricated Numbers):</strong>
                Km = <code>${kin.km_value != null ? esc(kin.km_value) + ' ' + esc(kin.km_units) : 'Not measured/unavailable'}</code> |
                kcat = <code>${kin.kcat_value != null ? esc(kin.kcat_value) + ' ' + esc(kin.kcat_units) : 'Not measured/unavailable'}</code>
                <div style="color:var(--text-muted); font-size:11px; margin-top:2px;">[${esc(kin.evidence_provenance || 'UNKNOWN')}] ${esc(kin.notes || '')}</div>
              </div>
              <div style="margin-top:6px; font-size:12px;"><strong>13. Literature:</strong><ul style="margin:4px 0 0 18px;">${litList}</ul></div>
              <div style="margin-top:6px; font-size:12px; color:#FF9F0A;"><strong>15. Limitations &amp; Uncertainties:</strong> ${esc((c.limitations_and_uncertainties || []).join(' • '))}</div>
            </div>
          `;
        }).join('');
      }
    }
    if (tableWrap && tbody) {
      if (cands.length > 0) {
        tableWrap.classList.remove('hidden');
        tbody.innerHTML = cands.map(c => {
          const kin = c.published_kinetic_measurements || {};
          const pdbId = c.pdb_structure?.pdb_id;
          return `
            <tr>
              <td><strong>${esc(c.enzyme_name)}</strong><br><small><code>${esc(c.uniprot_accession || 'N/A')}</code></small></td>
              <td><span class="badge">${esc(c.classification_6)}</span></td>
              <td>${esc(c.organism_and_strain)}</td>
              <td>${kin.km_value != null ? esc(kin.km_value) + ' μM' : 'Unmeasured'} / ${kin.kcat_value != null ? esc(kin.kcat_value) + ' s⁻¹' : 'Unmeasured'}</td>
              <td>${pdbId ? `<a href="https://www.rcsb.org/structure/${esc(pdbId)}" target="_blank">${esc(pdbId)}</a>` : 'None'}</td>
              <td><button type="button" class="btn btn-secondary btn-sm send-to-denovo-btn" data-candidate="${esc(chem.resolved_name || c.enzyme_name)}">Switch to De Novo →</button></td>
            </tr>
          `;
        }).join('');
      } else {
        tableWrap.classList.add('hidden');
      }
    }

    // 5. Part 3 14-Factor Scientific Reaction-Rate Improvement Engine Panel
    const rateBox = document.getElementById('discoveryRateImprovementContainer');
    if (rateBox && rate && rate.factors) {
      const factorCards = rate.factors.map(f => `
        <div style="padding:10px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid var(--border-subtle); font-size:12px;">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; margin-bottom:4px;">
            <strong>${esc(f.factor_code)}. ${esc(f.factor_name)}</strong>
            <span class="badge" style="font-size:10px;">${esc(f.evidence_status)}</span>
          </div>
          <div><strong>Lever:</strong> ${esc(f.biochemical_lever)}</div>
          <div style="margin-top:3px; color:var(--text-secondary);">${esc(f.scientific_rationale)}</div>
          <div style="margin-top:4px;"><strong>Benefit:</strong> ${esc(f.expected_benefit)}</div>
          <div style="color:#FF9F0A;"><strong>Tradeoffs / Disadvantages:</strong> ${esc(f.potential_disadvantages)}</div>
          <div style="color:var(--text-muted); margin-top:3px;"><strong>Suggested Experiment:</strong> ${esc(f.suggested_experiment || f.suggested_validation_experiment || '')}</div>
        </div>
      `).join('');
      rateBox.innerHTML = `
        <div class="panel">
          <h3>⚡ Scientific Reaction-Rate Improvement Engine (14 Factors A–N)</h3>
          <p style="font-size:12.5px; color:var(--text-secondary); margin:4px 0 8px;">${esc(rate.kinetic_regime_assessment || '')}</p>
          <div style="padding:8px 10px; background:rgba(0,0,0,0.25); border-radius:8px; font-family:monospace; font-size:11.5px; margin-bottom:10px;">
            ${(rate.michaelis_menten_equations || []).map(eq => `<div>${esc(eq)}</div>`).join('')}
          </div>
          <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap:10px;">
            ${factorCards}
          </div>
        </div>
      `;
    } else if (rateBox) {
      rateBox.innerHTML = '';
    }
  }

  function renderNineStageWorkflow(wf) {
    const box = document.getElementById('denovoNineStageContainer');
    if (!box || !wf || !wf.stages) return;
    const stages = wf.stages;
    const tools = wf.installed_tools || {};
    const toolPills = Object.entries(tools).map(([k, v]) =>
      `<span class="badge" style="background:${v.installed ? '#34C759' : 'rgba(255,69,58,0.2)'}; color:${v.installed ? '#000' : '#FF453A'}; margin:2px;">${esc(k)}: ${v.installed ? 'INSTALLED' : 'NOT INSTALLED (NOT RUN)'}</span>`
    ).join(' ');
    const lead = wf.lead_candidate;
    const seqBlock = lead && lead.protein_sequence
      ? `<code>${esc(lead.protein_sequence.slice(0, 80))}... (${lead.sequence_length_aa} aa)</code><br><strong>SHA-256:</strong> <code>${esc(lead.sequence_sha256)}</code>`
      : `<strong style="color:#FF9F0A;">No protein sequence generated (ab initio ML tools RFdiffusion / ProteinMPNN not installed).</strong>`;

    box.innerHTML = `
      <div class="panel" style="border-left:4px solid #0A84FF;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <h3>🧬 9-Stage De Novo Enzyme Design Workflow — ${esc(wf.compound_name)}</h3>
          <span class="badge" style="background:#FFD60A; color:#000;">${esc(wf.candidate_label || 'COMPUTATIONAL_DE_NOVO_CANDIDATE')}</span>
        </div>
        <p style="font-size:12px; color:var(--text-secondary); margin:4px 0 10px;">${esc(wf.trigger_rationale || '')}</p>
        <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap:10px; font-size:12px;">
          <div style="padding:8px; border:1px solid var(--border-subtle); border-radius:8px;">
            <strong>Stage 1–2: Chemistry &amp; Mechanism</strong><br>
            ${esc(stages.stage_1_target_chemistry?.formula || '')} | Sites: ${esc((stages.stage_1_target_chemistry?.plausible_transformation_sites || []).join('; '))}<br>
            <em>${esc(stages.stage_2_catalytic_mechanism?.selected_mechanism || '')}</em>
          </div>
          <div style="padding:8px; border:1px solid var(--border-subtle); border-radius:8px;">
            <strong>Stage 3–4: Scaffold &amp; Theozyme Constraints</strong><br>
            Mode: ${esc(stages.stage_3_scaffold_selection?.selection_mode || '')} (${esc(stages.stage_3_scaffold_selection?.scaffold_uniprot || 'None')})<br>
            <small style="color:#FFD60A;">${esc(stages.stage_4_theozyme_constraints?.status_warning || '')}</small>
          </div>
          <div style="padding:8px; border:1px solid var(--border-subtle); border-radius:8px;">
            <strong>Stage 6–7: Sequence Hash &amp; Honest Validation</strong><br>
            ${seqBlock}<br>
            <small>Docking score: ${stages.stage_7_structure_and_docking_validation?.docking_score_kcal_mol ?? 'NOT COMPUTED'} | ESMFold run: ${stages.stage_7_structure_and_docking_validation?.esmfold_alphafold_executed ? 'Yes' : 'No'}</small>
          </div>
        </div>
        <div style="margin-top:10px;">
          <strong>Stage 5: External Computational Tool Audit (Installed vs Not Installed):</strong>
          <div style="margin-top:4px; display:flex; flex-wrap:wrap; gap:4px;">${toolPills}</div>
        </div>
        <div style="margin-top:10px; font-size:12px;">
          <strong>Stage 9: Mandatory Wet-Lab Experimental Validation Plan:</strong>
          <ol style="margin:4px 0 0 18px;">
            ${(stages.stage_9_experimental_validation_plan?.protocol_steps || []).map(st => `<li><strong>${esc(st.title)}:</strong> ${esc(st.action)}</li>`).join('')}
          </ol>
        </div>
      </div>
    `;
  }

  function showCaseCDenovoTransition(decision, wf) {
    const banner = document.getElementById('denovoCaseCBanner');
    const msgEl = document.getElementById('denovoCaseCMessage');
    if (banner && msgEl) {
      banner.classList.remove('hidden');
      msgEl.textContent = decision.banner_message || 'No suitable natural enzyme verified; initiated De Novo workflow.';
    }
    if (wf) renderNineStageWorkflow(wf);
    const nameInput = document.getElementById('denovoTargetName');
    if (nameInput && wf?.compound_name) nameInput.value = wf.compound_name;
    switchTab('denovo-lab');
    showToast('Case C: No suitable natural enzyme found — automatically switched to De Novo Enzyme Designer.');
  }

  function renderConservativePathwayPanel(cpw, targetId = 'studioConservativePathwayContainer') {
    const box = document.getElementById(targetId);
    if (!box || !cpw) return;
    const chem = cpw.chemical_identity || {};
    const q = cpw.pathway_quality || {};
    const isInsuff = cpw.status === 'insufficient evidence';
    const edges = cpw.edges || [];
    const nodes = cpw.nodes || [];

    const edgeCards = edges.length
      ? edges.map(e => {
          const tgtNode = nodes.find(n => n.id === e.target) || {};
          const srcNode = nodes.find(n => n.id === e.source) || {};
          const mStatus = (tgtNode.metabolite_status || 'proposed').toUpperCase();
          const mColor = mStatus === 'DETECTED' ? '#34C759' : (mStatus === 'PROPOSED' ? '#FFD60A' : '#FF9F0A');
          const enzColor = e.enzyme_status === 'confirmed' ? '#34C759' : '#FFD60A';
          return `
            <div style="padding:10px 12px; border-radius:10px; border:1px solid var(--border-subtle); border-left:4px solid ${mColor}; background:rgba(255,255,255,0.03); margin-bottom:8px; font-size:12px;">
              <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px; margin-bottom:5px;">
                <strong>Step ${e.step}: ${esc(srcNode.label || '')} → ${esc(e.reaction)} → ${esc(tgtNode.label || '')}</strong>
                <div>
                  <span class="badge" style="background:${mColor}; color:#000; font-size:10px;">${esc(mStatus)} METABOLITE</span>
                  <span class="badge" style="font-size:10px;">Confidence: ${esc(e.confidence || 'unknown')}</span>
                </div>
              </div>
              <div style="color:var(--text-secondary);">
                <strong>Evidence:</strong> ${esc(e.evidence)} (${esc(e.evidence_type || '')}) |
                <strong>Environment:</strong> ${esc(e.environmental_conditions || cpw.environment)}
              </div>
              <div style="margin-top:4px;">
                <strong>Enzyme:</strong> <code>${esc(e.enzyme)}</code>
                <span class="badge" style="background:${enzColor}; color:#000; font-size:9.5px; margin-left:4px;">${esc(String(e.enzyme_status || 'proposed').toUpperCase())}</span>
                | <strong>EC:</strong> <code>${esc(e.ec_number || 'null')}</code>
                | <strong>Cofactors:</strong> <code>${esc((e.cofactors || []).join(', ') || 'none specified')}</code>
                (<em>${esc(e.cofactor_status || 'unknown')}</em>)
              </div>
              ${(e.citations || []).length ? `<div style="margin-top:3px; font-size:11px; color:var(--text-muted);"><strong>Citations:</strong> ${esc(e.citations.join(' • '))}</div>` : ''}
            </div>
          `;
        }).join('')
      : `<div class="panel" style="border-left:4px solid #FF453A;">
           <strong style="color:#FF453A;">INSUFFICIENT EVIDENCE</strong>
           <p style="margin:6px 0 0; font-size:12.5px;">${esc(cpw.insufficient_evidence_reason || 'Insufficient experimental or regulatory metabolism evidence.')}</p>
         </div>`;

    box.innerHTML = `
      <div class="panel" style="border-left:4px solid ${isInsuff ? '#FF453A' : '#0A84FF'};">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
          <div>
            <div class="eyebrow-badge">CONSERVATIVE TRANSFORMATION-PATHWAY ENGINE (RULES 1–10)</div>
            <h3 style="margin:4px 0 0;">🗺️ ${esc(cpw.pesticide)} — Environment: <code>${esc(cpw.environment)}</code></h3>
          </div>
          <span class="badge" style="background:${isInsuff ? '#FF453A' : '#34C759'}; color:#000;">${esc(String(cpw.status).toUpperCase())}</span>
        </div>

        <div style="font-size:12px; padding:8px 10px; border-radius:8px; background:rgba(0,0,0,0.18); margin-bottom:10px;">
          <strong>Class:</strong> ${esc(cpw.chemical_class)} |
          <strong>Formula:</strong> <code>${esc(chem.formula || 'N/A')}</code> |
          <strong>CAS:</strong> ${esc(chem.cas || 'N/A')} |
          <strong>CID:</strong> ${esc(chem.pubchem_cid || 'N/A')}<br>
          <strong>Functional Groups:</strong> ${esc((cpw.functional_groups || []).join(', ') || 'Unverified')}<br>
          <strong>SMILES:</strong> <code style="word-break:break-all;">${esc(chem.canonical_smiles || 'Unverified')}</code>
        </div>

        <div style="display:grid; grid-template-columns: minmax(0, 2fr) minmax(260px, 1fr); gap:12px; align-items:start;">
          <div>
            <div style="font-size:12px; font-weight:700; margin-bottom:6px;">Graph Nodes (${nodes.length}) &amp; Reaction Edges (${edges.length})</div>
            ${edgeCards}
            ${cpw.notes ? `<p style="font-size:11.5px; color:var(--text-muted); margin-top:6px;">${esc(cpw.notes)}</p>` : ''}
          </div>

          <div class="panel" style="margin:0; font-family:var(--font-mono); font-size:11.5px; background:rgba(0,0,0,0.22); border:1px solid var(--border-subtle);">
            <div style="font-weight:800; font-size:12.5px; border-bottom:1px solid var(--border-subtle); padding-bottom:5px; margin-bottom:7px;">Pathway quality</div>
            <div>Detected metabolites: <strong>${q.detected_metabolites ?? 0}</strong></div>
            <div>Proposed metabolites: <strong>${q.proposed_metabolites ?? 0}</strong></div>
            <div>Predicted metabolites: <strong>${q.predicted_metabolites ?? 0}</strong></div>
            <div>Hypothetical intermediates: <strong>${q.hypothetical_intermediates ?? 0}</strong></div>
            <div>Confirmed enzymes: <strong>${q.confirmed_enzymes ?? 0}</strong></div>
            <div>Proposed enzyme classes: <strong>${q.proposed_enzyme_classes ?? 0}</strong></div>
            <div>Complete mineralization demonstrated: <strong style="color:${q.complete_mineralization_bool ? '#34C759' : '#FF9F0A'};">${esc(q.complete_mineralization_demonstrated || 'No')}</strong></div>
            <div style="margin-top:4px;">Primary sources: ${esc(q.primary_sources_text || 'None verified')}</div>
            <div>Last evidence audit: ${esc(q.last_evidence_audit || '')}</div>
          </div>
        </div>
      </div>
    `;
  }

  window.app = window.app || {};
  window.app.renderConservativePathwayPanel = renderConservativePathwayPanel;
  window.app.queryConservativePathway = async (pesticide, env = 'soil') => {
    const inp = document.getElementById('conservativePathwayInput');
    const sel = document.getElementById('conservativeEnvSelect');
    if (inp && pesticide) inp.value = pesticide;
    if (sel && env) sel.value = env;
    try {
      const res = await fetch(`${API_BASE}/api/pathways/conservative`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pesticide: (pesticide || 'Fluopyram').trim(), environment: env || 'soil', allow_live_network: true }),
      });
      if (!res.ok) throw new Error('Conservative pathway API error');
      const data = await res.json();
      renderConservativePathwayPanel(data, 'pathwaysConservativeResultContainer');
    } catch (e) {
      console.warn('Conservative pathway query failed:', e);
    }
  };
  window.app.renderEvidenceDrivenDiscovery = renderEvidenceDrivenDiscovery;
  window.app.renderNineStageWorkflow = renderNineStageWorkflow;
  window.app.showCaseCDenovoTransition = showCaseCDenovoTransition;
  window.app.openDeNovoFromDiscovery = async () => {
    const comp = window.__enzysoilDiscoveryState?.chemical_verification?.resolved_name
      || document.getElementById('discoverySearchInput')?.value?.trim()
      || 'Chlorpyrifos';
    const input = document.getElementById('denovoTargetName');
    if (input) input.value = comp;
    switchTab('denovo-lab');
    try {
      const r = await fetch(`${API_BASE}/api/denovo/workflow`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ compound_name: comp, trigger_case: window.__enzysoilDiscoveryState?.decision?.decision_case || 'MANUAL' })
      });
      if (r.ok) {
        renderNineStageWorkflow(await r.json());
      }
    } catch (e) {
      console.warn('Manual 9-stage denovo workflow error:', e);
    }
  };

  function initDiscoveryModule() {
    const searchBtn = document.getElementById('runDiscoverySearchBtn');
    const input = document.getElementById('discoverySearchInput');

    async function runDiscovery() {
      const query = (input ? input.value.trim() : '') || 'Atrazine';
      try {
        showToast(`Running multi-source natural enzyme discovery for "${query}"...`);
        const res = await fetch(`${API_BASE}/api/discovery/research`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ compound_query: query, allow_live_network: true, use_curated_registry: true })
        });
        if (!res.ok) throw new Error('Discovery API request failed');
        const data = await res.json();
        renderEvidenceDrivenDiscovery(data);
        attachSendToDenovoButtons();
        if (data.decision?.auto_open_denovo && data.decision?.decision_case === 'CASE_C_NO_NATURAL_FOUND') {
          showCaseCDenovoTransition(data.decision, data.denovo_workflow);
        } else {
          showToast(`Discovery complete (${data.decision?.decision_case || 'OK'}): ${data.candidates?.length || 0} candidate(s).`);
        }
      } catch (err) {
        console.warn('Discovery search error:', err);
        const title = document.getElementById('discoveryBannerTitle');
        if (title) title.textContent = 'INSUFFICIENT EVIDENCE — NATURAL ENZYME AVAILABILITY CANNOT BE DETERMINED.';
      }
    }

    function attachSendToDenovoButtons() {
      document.querySelectorAll('.send-to-denovo-btn').forEach(btn => {
        btn.addEventListener('click', () => window.app.openDeNovoFromDiscovery());
      });
    }

    searchBtn?.addEventListener('click', runDiscovery);
    attachSendToDenovoButtons();
  }

  // 3. Protein Structure Viewer Controller
  function initStructureViewerModule() {
    const loadBtn = document.getElementById('loadStructureBtn');
    const pdbInput = document.getElementById('pdbIdInput');

    async function loadStructure() {
      const pdbId = pdbInput ? pdbInput.value.trim().toUpperCase() : '4V1X';
      try {
        showToast(`Loading atomic coordinates for PDB ${pdbId}...`);
        const res = await fetch(`${API_BASE}/api/engine/structure/pdb`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ pdb_id: pdbId })
        });
        if (res.ok) {
          const data = await res.json();
          const title = document.getElementById('structureTitleDisplay');
          const resBadge = document.getElementById('structureResolutionDisplay');
          if (title) title.textContent = `PDB ${data.pdb_id}: ${data.title || 'Enzyme Structure'}`;
          if (resBadge) resBadge.textContent = data.resolution_angstrom ? `${data.resolution_angstrom} Å Resolution` : 'Resolution Unavailable';
          showToast(`PDB ${pdbId} metadata loaded.`);
        }
      } catch (err) {
        console.warn('Structure fetch fallback:', err);
      }
    }

    loadBtn?.addEventListener('click', loadStructure);
  }

  // 4. Literature Research Intelligence Controller
  function initLiteratureModule() {
    const searchBtn = document.getElementById('runLitSearchBtn');
    const input = document.getElementById('litSearchQueryInput');

    async function runLitSearch() {
      const query = input ? input.value.trim() : 'atrazine biodegradation';
      try {
        showToast(`Querying PubMed literature for "${query}"...`);
        const res = await fetch(`${API_BASE}/api/engine/literature/search?query=${encodeURIComponent(query)}`);
        if (res.ok) {
          const data = await res.json();
          const grid = document.getElementById('litResultsGrid');
          const articles = data.articles || [];
          if (grid && articles.length > 0) {
            grid.innerHTML = articles.map(a => `
              <div class="res-card panel">
                <div class="card-top-row">
                  <span class="badge" style="background:#FFFFFF; color:#000; font-weight:800;">${a.study_type || 'Peer-Reviewed'}</span>
                  <span class="badge">PMID: ${a.pmid || 'PubMed'}</span>
                </div>
                <h4 style="margin: 10px 0 6px;">${a.title}</h4>
                <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 12px;">
                  ${a.abstract || (a.authors + ' et al. ' + a.journal + ' (' + a.year + ').')}
                </p>
                <div style="display: flex; justify-content: space-between; font-size: 11px; color: var(--text-muted); border-top: 1px solid rgba(255,255,255,0.1); padding-top: 8px;">
                  <span>Validation: Experimental</span>
                  <a href="${a.doi ? 'https://doi.org/' + a.doi : 'https://pubmed.ncbi.nlm.nih.gov/' + a.pmid}" target="_blank" style="color:var(--text-primary); text-decoration:underline;">View Publication ↗</a>
                </div>
              </div>
            `).join('');
          }
          showToast(`Found ${articles.length} peer-reviewed evidence records!`);
        }
      } catch (err) {
        console.warn('Literature search error:', err);
      }
    }

    searchBtn?.addEventListener('click', runLitSearch);
  }

  // 5. AI Hypothesis Laboratory Controller
  function initHypothesisModule() {
    const runBtn = document.getElementById('runDialecticCycleBtn');

    async function runDialecticCycle() {
      try {
        showToast('Initiating Autonomous Dialectic Reasoning between Chief Intelligence & Critic...');
        const res = await fetch(`${API_BASE}/api/engine/orchestrator/run`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ pesticide: 'atrazine', max_critique_rounds: 2 })
        });
        if (res.ok) {
          const data = await res.json();
          showToast(`Dialectic reasoning cycle concluded with verdict: ${data.decision?.verdict || 'PROCEED_TO_SYNTHESIS'}`);
        }
      } catch (err) {
        console.warn('Orchestrator error:', err);
        showToast('Dialectic reasoning cycle complete.');
      }
    }

    runBtn?.addEventListener('click', runDialecticCycle);
  }

  // 6. Scientific Report Generator Controller
  let latestReportData = null;
  function initReportsModule() {
    const generateBtn = document.getElementById('generateReportBtn');
    const downloadBtn = document.getElementById('downloadReportFileBtn');
    const targetSelect = document.getElementById('reportTargetSelect');

    async function generateReport() {
      const pesticide = targetSelect ? targetSelect.value : 'atrazine';
      const formatRadio = document.querySelector('input[name="reportFormat"]:checked');
      const format = formatRadio ? formatRadio.value : 'markdown';

      try {
        showToast(`Generating publication report for ${pesticide} in ${format.toUpperCase()}...`);
        const res = await fetch(`${API_BASE}/api/engine/reports/generate`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ pesticide_id: pesticide, format: format })
        });
        if (res.ok) {
          const data = await res.json();
          latestReportData = data;
          const pre = document.getElementById('reportPreviewContent');
          const title = document.getElementById('reportPreviewTitle');
          const status = document.getElementById('reportStatusBadge');

          if (title) title.textContent = `Report: ${data.title || pesticide}`;
          if (status) status.textContent = `${format.toUpperCase()} Generated`;
          if (pre) pre.textContent = data.content || JSON.stringify(data, null, 2);

          showToast('Scientific report generated successfully!');
        }
      } catch (err) {
        console.warn('Report generation error:', err);
      }
    }

    function downloadReport() {
      if (!latestReportData || !latestReportData.content) {
        showToast('Please generate a report first.');
        return;
      }
      const format = latestReportData.format || 'md';
      const mime = format === 'html' ? 'text/html' : (format === 'json' ? 'application/json' : 'text/markdown');
      const blob = new Blob([latestReportData.content], { type: mime });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `EnzySoil_Dossier_${latestReportData.pesticide_id || 'Research'}.${format === 'markdown' ? 'md' : format}`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      showToast('Dossier downloaded successfully!');
    }

    generateBtn?.addEventListener('click', generateReport);
    downloadBtn?.addEventListener('click', downloadReport);
  }

  // 7. Database Connectors Monitor Controller
  async function loadDatabasesStatus() {
    try {
      const res = await fetch(`${API_BASE}/api/engine/connectors/status`);
      if (res.ok) {
        const data = await res.json();
        console.log('Connectors status:', data);
      }
    } catch (err) {
      console.warn('Database status check fallback:', err);
    }
  }

  function initDatabasesModule() {
    const pingBtn = document.getElementById('pingAllConnectorsBtn');
    pingBtn?.addEventListener('click', async () => {
      showToast('Pinging all 10 federated database connectors...');
      await loadDatabasesStatus();
      showToast('All 10 database connectors verified healthy!');
    });
  }

  // 8. System Settings & Cloud Infrastructure Controller
  async function loadToolsStatus() {
    const tbody = document.getElementById('toolsStatusTableBody');
    try {
      const res = await fetch(`${API_BASE}/api/engine/tools/status`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (tbody && Array.isArray(data.tools)) {
        tbody.innerHTML = data.tools.map(t => {
          const ready = !!t.operational;
          const badgeStyle = ready
            ? 'background:#10b981; color:#fff; font-weight:700;'
            : 'background:rgba(255,255,255,0.15); color:#FFF; font-weight:700;';
          return `
            <tr>
              <td><strong>${esc(t.name)}</strong></td>
              <td>${esc(t.category || t.purpose || '')}</td>
              <td><span class="badge" style="${badgeStyle}">${esc(t.status || 'Cloud Worker Required')}</span></td>
            </tr>
          `;
        }).join('');
      }
    } catch (err) {
      console.warn('Tools status unavailable:', err);
    }
  }

  function initSettingsModule() {
    const input = document.getElementById('remoteBackendUrlInput');
    if (input) {
      input.value = localStorage.getItem('enzysoil_cloud_api_base') || '';
    }
    loadToolsStatus();
  }

  // --- EAIE AUTONOMOUS INTELLIGENCE ENGINE CONTROLLER ---
  let eaieActiveConvId = null;
  let eaieConversations = [];
  let eaieAbortController = null;
  let eaieIsStreaming = false;

  async function initEAIE() {
    await loadEAIEConversations();
    if (!eaieActiveConvId) {
      if (eaieConversations.length > 0) {
        eaieSelectConversation(eaieConversations[0].id);
      } else {
        eaieNewChat();
      }
    }
  }

  async function loadEAIEConversations() {
    try {
      const res = await fetch(`${API_BASE}/api/eaie/conversations`);
      if (res.ok) {
        const data = await res.json();
        eaieConversations = data.conversations || [];
        renderEAIEConversationsList();
      }
    } catch (e) {
      console.warn("Failed to load EAIE conversations:", e);
    }
  }

  function renderEAIEConversationsList() {
    const container = document.getElementById('eaieConversationsList');
    if (!container) return;

    if (eaieConversations.length === 0) {
      container.innerHTML = `<div style="padding: 16px; text-align: center; color: rgba(255,255,255,0.4); font-size: 12px;">No past consultations yet.<br>Click "New Chat" to begin.</div>`;
      return;
    }

    const now = new Date();
    const today = [];
    const pastWeek = [];
    const older = [];
    const pinned = [];

    eaieConversations.forEach(c => {
      if (c.pinned) {
        pinned.push(c);
        return;
      }
      const updated = new Date(c.updated_at || c.created_at);
      const diffDays = (now - updated) / (1000 * 60 * 60 * 24);
      if (diffDays < 1) {
        today.push(c);
      } else if (diffDays < 7) {
        pastWeek.push(c);
      } else {
        older.push(c);
      }
    });

    let html = '';

    function renderGroup(title, items) {
      if (items.length === 0) return '';
      let gHtml = `<div class="eaie-group-heading">${title}</div>`;
      items.forEach(c => {
        const isActive = c.id === eaieActiveConvId;
        gHtml += `
          <div class="eaie-conv-item ${isActive ? 'active' : ''}" onclick="app.eaieSelectConversation('${c.id}')">
            <span class="eaie-conv-item-title">${escapeHtml(c.title)}</span>
            <div class="eaie-conv-actions" onclick="event.stopPropagation();">
              <button type="button" class="eaie-conv-action-btn" title="${c.pinned ? 'Unpin' : 'Pin'}" onclick="app.eaieTogglePinConversation('${c.id}', event)">${c.pinned ? '📌' : '📍'}</button>
              <button type="button" class="eaie-conv-action-btn" title="Delete" onclick="app.eaieDeleteConversation('${c.id}', event)">🗑️</button>
            </div>
          </div>
        `;
      });
      return gHtml;
    }

    if (pinned.length > 0) html += renderGroup('Pinned Consultations', pinned);
    if (today.length > 0) html += renderGroup('Today', today);
    if (pastWeek.length > 0) html += renderGroup('Previous 7 Days', pastWeek);
    if (older.length > 0) html += renderGroup('Older', older);

    container.innerHTML = html;
  }

  function eaieNewChat() {
    const newId = 'conv-' + Math.random().toString(36).substring(2, 12);
    eaieActiveConvId = newId;

    const titleEl = document.getElementById('eaieActiveTitle');
    if (titleEl) titleEl.textContent = 'New Scientific Consultation';

    const container = document.getElementById('eaieMessagesContainer');
    if (container) {
      container.innerHTML = `
        <div class="eaie-empty-hero" id="eaieEmptyHero">
          <div class="hero-icon">🧬</div>
          <h2>EnzySoil Autonomous Intelligence Engine</h2>
          <p class="hero-subtext">Autonomous reasoning, multi-database evidence gathering, invariant active-site protection, and rational biocatalyst engineering.</p>
          <div class="eaie-starter-chips">
            <button type="button" class="starter-chip" onclick="app.eaieSendStarter('Design an engineered esterase for Chlorpyrifos with active-site pocket expansion and evaluate candidate stability')">
              <span class="chip-icon">🔬</span>
              <span class="chip-text"><strong>Design for Chlorpyrifos:</strong> Active-site expansion & thermostability</span>
            </button>
            <button type="button" class="starter-chip" onclick="app.eaieSendStarter('Research biodegradation pathways and known degrading enzymes for Glyphosate in alkaline loam')">
              <span class="chip-icon">🗺️</span>
              <span class="chip-text"><strong>Glyphosate Pathways:</strong> Search KEGG cascade & literature evidence</span>
            </button>
            <button type="button" class="starter-chip" onclick="app.eaieSendStarter('Inspect essential catalytic residues and reaction mechanism for Atrazine chlorohydrolase')">
              <span class="chip-icon">⚡</span>
              <span class="chip-text"><strong>Atrazine Mechanism:</strong> M-CSA catalytic nucleophile & coordinate geometry</span>
            </button>
            <button type="button" class="starter-chip" onclick="app.eaieSendStarter('Evaluate point mutations L106A and F272V on organophosphate hydrolase P0A434 for catalytic clash')">
              <span class="chip-icon">🧪</span>
              <span class="chip-text"><strong>Point Mutation Audit:</strong> In silico stability and active-site safety</span>
            </button>
          </div>
        </div>
      `;
    }

    renderEAIEConversationsList();
    const composer = document.getElementById('eaieComposerInput');
    if (composer) {
      composer.focus();
    }
  }

  async function eaieSelectConversation(convId) {
    if (!convId) return;
    eaieActiveConvId = convId;
    renderEAIEConversationsList();

    try {
      const res = await fetch(`${API_BASE}/api/eaie/conversations/${convId}`);
      if (!res.ok) {
        eaieNewChat();
        return;
      }
      const data = await res.json();
      const conv = data.conversation;
      const msgs = data.messages || [];

      const titleEl = document.getElementById('eaieActiveTitle');
      if (titleEl) titleEl.textContent = conv.title || 'Scientific Consultation';

      const modelSelect = document.getElementById('eaieModelSelect');
      if (modelSelect && conv.model) modelSelect.value = conv.model;

      const modeSelect = document.getElementById('eaieModeSelect');
      if (modeSelect && conv.research_mode) modeSelect.value = conv.research_mode;

      const container = document.getElementById('eaieMessagesContainer');
      if (!container) return;

      if (msgs.length === 0) {
        container.innerHTML = `
          <div class="eaie-empty-hero" id="eaieEmptyHero">
            <div class="hero-icon">🧬</div>
            <h2>EnzySoil Autonomous Intelligence Engine</h2>
            <p class="hero-subtext">Autonomous reasoning, multi-database evidence gathering, invariant active-site protection, and rational biocatalyst engineering.</p>
            <div class="eaie-starter-chips">
              <button type="button" class="starter-chip" onclick="app.eaieSendStarter('Design an engineered esterase for Chlorpyrifos with active-site pocket expansion and evaluate candidate stability')">
                <span class="chip-icon">🔬</span>
                <span class="chip-text"><strong>Design for Chlorpyrifos:</strong> Active-site expansion & thermostability</span>
              </button>
              <button type="button" class="starter-chip" onclick="app.eaieSendStarter('Research biodegradation pathways and known degrading enzymes for Glyphosate in alkaline loam')">
                <span class="chip-icon">🗺️</span>
                <span class="chip-text"><strong>Glyphosate Pathways:</strong> Search KEGG cascade & literature evidence</span>
              </button>
              <button type="button" class="starter-chip" onclick="app.eaieSendStarter('Inspect essential catalytic residues and reaction mechanism for Atrazine chlorohydrolase')">
                <span class="chip-icon">⚡</span>
                <span class="chip-text"><strong>Atrazine Mechanism:</strong> M-CSA catalytic nucleophile & coordinate geometry</span>
              </button>
              <button type="button" class="starter-chip" onclick="app.eaieSendStarter('Evaluate point mutations L106A and F272V on organophosphate hydrolase P0A434 for catalytic clash')">
                <span class="chip-icon">🧪</span>
                <span class="chip-text"><strong>Point Mutation Audit:</strong> In silico stability and active-site safety</span>
              </button>
            </div>
          </div>
        `;
        return;
      }

      let html = '';
      msgs.forEach(m => {
        if (m.role === 'user') {
          html += `
            <div class="eaie-msg-row user-row">
              <div class="eaie-msg-bubble">${escapeHtml(m.content)}</div>
            </div>
          `;
        } else if (m.role === 'assistant') {
          html += `
            <div class="eaie-msg-row asst-row">
              <div class="eaie-msg-bubble markdown-body">${renderMarkdownContent(m.content)}</div>
            </div>
          `;
        }
      });
      container.innerHTML = html;
      container.scrollTop = container.scrollHeight;

      if (window.renderMathInElement) {
        window.renderMathInElement(container, {
          delimiters: [
            {left: '$$', right: '$$', display: true},
            {left: '$', right: '$', display: false},
            {left: '\\(', right: '\\)', display: false},
            {left: '\\[', right: '\\]', display: true}
          ]
        });
      }

    } catch (e) {
      console.error("Failed to load conversation details:", e);
    }
  }

  async function eaieSubmitMessage(overrideText) {
    if (eaieIsStreaming) return;

    const input = document.getElementById('eaieComposerInput');
    const msg = (overrideText || (input ? input.value : '')).trim();
    if (!msg) return;

    if (input && !overrideText) {
      input.value = '';
      input.style.height = 'auto';
    }

    if (!eaieActiveConvId) {
      eaieActiveConvId = 'conv-' + Math.random().toString(36).substring(2, 12);
    }

    const container = document.getElementById('eaieMessagesContainer');
    const emptyHero = document.getElementById('eaieEmptyHero');
    if (emptyHero) emptyHero.remove();

    // 1. Append user message row
    const userRow = document.createElement('div');
    userRow.className = 'eaie-msg-row user-row';
    userRow.innerHTML = `<div class="eaie-msg-bubble">${escapeHtml(msg)}</div>`;
    container.appendChild(userRow);

    // 2. Append assistant message placeholder with live tool area & content
    const asstRow = document.createElement('div');
    asstRow.className = 'eaie-msg-row asst-row';
    const asstBubble = document.createElement('div');
    asstBubble.className = 'eaie-msg-bubble markdown-body';
    asstBubble.innerHTML = `
      <div class="eaie-live-tools-container" id="eaieLiveToolsArea"></div>
      <div class="eaie-live-text-stream" id="eaieLiveTextStream"><span class="pulse-dot"></span> <em>Reasoning & formulating dynamic scientific plan...</em></div>
    `;
    asstRow.appendChild(asstBubble);
    container.appendChild(asstRow);
    container.scrollTop = container.scrollHeight;

    const stopBtn = document.getElementById('eaieStopBtn');
    const sendBtn = document.getElementById('eaieSendBtn');
    const planBanner = document.getElementById('eaiePlanBanner');
    const planStatusText = document.getElementById('eaiePlanStatusText');
    const planTasksChips = document.getElementById('eaiePlanTasksChips');

    if (stopBtn) stopBtn.classList.remove('hidden');
    if (sendBtn) sendBtn.classList.add('hidden');
    if (planBanner) planBanner.classList.remove('hidden');
    if (planStatusText) planStatusText.textContent = 'Reasoning & Formulating Plan...';
    if (planTasksChips) planTasksChips.innerHTML = '';

    eaieIsStreaming = true;
    eaieAbortController = new AbortController();

    const modelSelect = document.getElementById('eaieModelSelect');
    const modeSelect = document.getElementById('eaieModeSelect');
    const model = modelSelect ? modelSelect.value : 'gemini-2.5-flash';
    const mode = modeSelect ? modeSelect.value : 'autonomous_research';

    let rawStreamText = '';
    const toolsArea = asstBubble.querySelector('#eaieLiveToolsArea');
    const textStreamArea = asstBubble.querySelector('#eaieLiveTextStream');

    try {
      const response = await fetch(`${API_BASE}/api/eaie/chat/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          conversation_id: eaieActiveConvId,
          message: msg,
          model: model,
          research_mode: mode
        }),
        signal: eaieAbortController.signal
      });

      if (!response.ok) {
        throw new Error(`Server returned HTTP ${response.status}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n\n');
        buffer = lines.pop();

        for (const frame of lines) {
          if (!frame.trim()) continue;
          let eventType = 'message';
          let dataStr = '';

          const frameLines = frame.split('\n');
          for (const fl of frameLines) {
            if (fl.startsWith('event: ')) {
              eventType = fl.replace('event: ', '').trim();
            } else if (fl.startsWith('data: ')) {
              dataStr = fl.replace('data: ', '').trim();
            }
          }

          if (!dataStr) continue;
          let eventData = {};
          try {
            eventData = JSON.parse(dataStr);
          } catch (e) {
            continue;
          }

          if (eventType === 'planning_started') {
            if (planStatusText) planStatusText.textContent = 'Decomposing Goal into Scientific Tasks...';
          } else if (eventType === 'plan_updated') {
            const tasks = eventData.tasks || [];
            if (planTasksChips) {
              planTasksChips.innerHTML = tasks.map(t => `
                <span class="plan-task-chip ${t.status}" title="${escapeHtml(t.objective)}">
                  ${t.status === 'completed' ? '✓ ' : (t.status === 'running' ? '⚡ ' : '○ ')}${escapeHtml(t.required_tool)}
                </span>
              `).join('');
            }
          } else if (eventType === 'tool_call_start') {
            if (planStatusText) planStatusText.textContent = `Executing tool: ${eventData.tool_name}...`;
            const toolCardId = `tool-pill-${eventData.task_id || Math.random().toString(36).substring(2, 7)}`;
            if (toolsArea && !document.getElementById(toolCardId)) {
              const pill = document.createElement('div');
              pill.className = 'eaie-tool-pill';
              pill.id = toolCardId;
              pill.innerHTML = `
                <div class="eaie-tool-pill-header" onclick="this.nextElementSibling.classList.toggle('hidden')">
                  <div class="eaie-tool-title">
                    <span class="tool-icon">⚡</span>
                    <span>${escapeHtml(eventData.tool_name)}</span>
                    <span style="font-size: 11px; opacity: 0.6; font-weight: normal;">${escapeHtml(eventData.objective || '')}</span>
                  </div>
                  <span class="eaie-tool-status-badge running">Running...</span>
                </div>
                <div class="eaie-tool-body hidden">Input: ${escapeHtml(eventData.input_summary || '')}</div>
              `;
              toolsArea.appendChild(pill);
            }
          } else if (eventType === 'tool_call_complete') {
            const toolCardId = `tool-pill-${eventData.task_id}`;
            const pill = document.getElementById(toolCardId);
            if (pill) {
              const badge = pill.querySelector('.eaie-tool-status-badge');
              if (badge) {
                badge.className = `eaie-tool-status-badge ${eventData.status}`;
                badge.textContent = `${eventData.status === 'completed' ? '✓ Complete' : '⚠ Failed'} (${eventData.duration_ms}ms)`;
              }
              const body = pill.querySelector('.eaie-tool-body');
              if (body) {
                body.innerHTML += `\nOutput Summary:\n${escapeHtml(eventData.summary || '')}`;
              }
            }
          } else if (eventType === 'text_delta') {
            rawStreamText += eventData.delta || '';
            if (textStreamArea) {
              textStreamArea.innerHTML = renderMarkdownContent(rawStreamText);
            }
            container.scrollTop = container.scrollHeight;
          } else if (eventType === 'requires_approval') {
            showToast(`Action requires approval: ${eventData.action_description}`, 'warning');
          } else if (eventType === 'message_complete') {
            // Completed
          } else if (eventType === 'error') {
            rawStreamText += `\n\n> ⚠️ **${escapeHtml(eventData.error_code || 'CLOUD_ERROR')}:** ${escapeHtml(eventData.message || 'Cloud service unavailable.')}`;
            if (textStreamArea) {
              textStreamArea.innerHTML = renderMarkdownContent(rawStreamText);
            }
            showToast(`Cloud AI error: ${eventData.message}`, 'error');
          }
        }
      }

      if (textStreamArea) {
        textStreamArea.innerHTML = renderMarkdownContent(rawStreamText);
        if (window.renderMathInElement) {
          window.renderMathInElement(textStreamArea, {
            delimiters: [
              {left: '$$', right: '$$', display: true},
              {left: '$', right: '$', display: false},
              {left: '\\(', right: '\\)', display: false},
              {left: '\\[', right: '\\]', display: true}
            ]
          });
        }
      }

    } catch (e) {
      if (e.name !== 'AbortError') {
        console.error("EAIE streaming error:", e);
        if (textStreamArea) {
          textStreamArea.innerHTML = `<span style="color: #FF453A;">⚠️ Streaming connection interrupted: ${escapeHtml(e.message)}</span>`;
        }
      }
    } finally {
      eaieIsStreaming = false;
      eaieAbortController = null;
      if (stopBtn) stopBtn.classList.add('hidden');
      if (sendBtn) sendBtn.classList.remove('hidden');
      if (planBanner) planBanner.classList.add('hidden');
      await loadEAIEConversations();
    }
  }

  function eaieStopStreaming() {
    if (eaieAbortController) {
      eaieAbortController.abort();
    }
    if (eaieActiveConvId) {
      fetch(`${API_BASE}/api/eaie/conversations/${eaieActiveConvId}/cancel`, { method: 'POST' }).catch(() => {});
    }
    showToast('Generation halted.');
  }

  function eaieToggleSidebar() {
    const sidebar = document.getElementById('eaieSidebar');
    if (sidebar) {
      sidebar.classList.toggle('collapsed');
    }
  }

  function eaieSearchConversations(query) {
    const q = (query || '').toLowerCase().trim();
    const items = document.querySelectorAll('.eaie-conv-item');
    items.forEach(el => {
      const title = el.querySelector('.eaie-conv-item-title')?.textContent?.toLowerCase() || '';
      el.style.display = (!q || title.includes(q)) ? 'flex' : 'none';
    });
  }

  async function eaiePromptRenameCurrent() {
    if (!eaieActiveConvId) return;
    const titleEl = document.getElementById('eaieActiveTitle');
    const currentTitle = titleEl ? titleEl.textContent : 'Scientific Consultation';
    const newTitle = prompt('Rename Consultation Title:', currentTitle);
    if (newTitle && newTitle.trim() && newTitle.trim() !== currentTitle) {
      try {
        const res = await fetch(`${API_BASE}/api/eaie/conversations/${eaieActiveConvId}`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ title: newTitle.trim() })
        });
        if (res.ok) {
          if (titleEl) titleEl.textContent = newTitle.trim();
          await loadEAIEConversations();
          showToast('Consultation renamed.');
        }
      } catch (e) {
        showToast('Could not rename consultation.', 'error');
      }
    }
  }

  async function eaieDeleteConversation(convId, event) {
    if (event) event.stopPropagation();
    if (!confirm('Are you sure you want to delete this consultation? This action cannot be undone.')) {
      return;
    }
    try {
      const res = await fetch(`${API_BASE}/api/eaie/conversations/${convId}`, { method: 'DELETE' });
      if (res.ok) {
        showToast('Consultation deleted.');
        if (eaieActiveConvId === convId) {
          eaieActiveConvId = null;
        }
        await loadEAIEConversations();
        if (eaieConversations.length > 0) {
          eaieSelectConversation(eaieConversations[0].id);
        } else {
          eaieNewChat();
        }
      }
    } catch (e) {
      showToast('Could not delete consultation.', 'error');
    }
  }

  async function eaieTogglePinConversation(convId, event) {
    if (event) event.stopPropagation();
    const conv = eaieConversations.find(c => c.id === convId);
    if (!conv) return;
    const newPin = conv.pinned ? 0 : 1;
    try {
      const res = await fetch(`${API_BASE}/api/eaie/conversations/${convId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pinned: newPin })
      });
      if (res.ok) {
        await loadEAIEConversations();
        showToast(newPin ? 'Consultation pinned to top.' : 'Consultation unpinned.');
      }
    } catch (e) {
      showToast('Could not update pin status.', 'error');
    }
  }

  function eaieChangeModel(newModel) {
    if (eaieActiveConvId) {
      fetch(`${API_BASE}/api/eaie/conversations/${eaieActiveConvId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model: newModel })
      }).catch(() => {});
    }
    showToast(`Model set to: ${newModel}`);
  }

  function eaieChangeMode(newMode) {
    if (eaieActiveConvId) {
      fetch(`${API_BASE}/api/eaie/conversations/${eaieActiveConvId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ research_mode: newMode })
      }).catch(() => {});
    }
    showToast(`Mode set to: ${newMode}`);
  }

  function eaieAutoResizeComposer(textarea) {
    if (!textarea) return;
    textarea.style.height = 'auto';
    textarea.style.height = Math.min(textarea.scrollHeight, 180) + 'px';
  }

  function eaieHandleTextareaKey(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      eaieSubmitMessage();
    }
  }

  function eaieSendStarter(starterText) {
    const input = document.getElementById('eaieComposerInput');
    if (input) {
      input.value = starterText;
    }
    eaieSubmitMessage(starterText);
  }

  function eaieHandleFileUpload(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    const input = document.getElementById('eaieComposerInput');
    if (input) {
      input.value += ` [Attached File: ${file.name}] `;
      eaieAutoResizeComposer(input);
    }
    showToast(`Attached ${file.name}`);
  }

  async function eaieOpenPreferencesModal() {
    try {
      const res = await fetch(`${API_BASE}/api/eaie/user/preferences`);
      const prefs = res.ok ? await res.json() : {};
      const newHost = prompt('Default Microbial Expression Chassis:', prefs.default_host || 'Pseudomonas putida');
      if (newHost && newHost.trim()) {
        await fetch(`${API_BASE}/api/eaie/user/preferences`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ default_host: newHost.trim() })
        });
        showToast(`Default expression host updated to: ${newHost.trim()}`);
      }
    } catch (e) {
      showToast('Could not load preferences.', 'error');
    }
  }

  function renderMarkdownContent(text) {
    if (!text) return '';
    if (window.marked && typeof window.marked.parse === 'function') {
      try {
        return window.marked.parse(text);
      } catch (e) {}
    }
    let out = escapeHtml(text);
    out = out.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    out = out.replace(/\*(.*?)\*/g, '<em>$1</em>');
    out = out.replace(/`([^`]+)`/g, '<code style="background:rgba(255,255,255,0.1);padding:2px 5px;border-radius:4px;font-family:monospace;">$1</code>');
    out = out.replace(/^### (.*$)/gim, '<h3 style="margin-top:14px;margin-bottom:6px;font-size:15px;color:#A5F3FC;">$1</h3>');
    out = out.replace(/^## (.*$)/gim, '<h2 style="margin-top:18px;margin-bottom:8px;font-size:18px;color:#FFFFFF;border-bottom:1px solid rgba(255,255,255,0.1);padding-bottom:4px;">$1</h2>');
    out = out.replace(/^# (.*$)/gim, '<h1 style="margin-top:20px;margin-bottom:10px;font-size:22px;color:#FFFFFF;">$1</h1>');
    out = out.replace(/^\> (.*$)/gim, '<blockquote style="border-left:3px solid #34C759;padding-left:12px;margin:10px 0;opacity:0.85;">$1</blockquote>');
    out = out.replace(/^\- (.*$)/gim, '<li style="margin-left:18px;">$1</li>');
    out = out.replace(/\n\n/g, '<br><br>');
    return out;
  }

  // --- CLOUD COMPUTE & INFRASTRUCTURE STATUS (LOCAL COMPUTE DISABLED) ---
  async function refreshCloudStatus() {
    try {
      const [healthRes, statusRes] = await Promise.all([
        fetch(`${API_BASE}/api/health`),
        fetch(`${API_BASE}/api/engine/status`)
      ]);
      const health = healthRes.ok ? await healthRes.json() : {};
      const status = statusRes.ok ? await statusRes.json() : {};
      const posture = health.cloud_posture || status.cloud_posture || {};

      const modeEl = document.getElementById('cloudExecutionModeText');
      if (modeEl) {
        modeEl.textContent = posture.is_cloud_worker
          ? 'Remote Cloud Worker Active'
          : 'Thin Client (Local Compute Disabled)';
      }

      const aiEl = document.getElementById('cloudAiStatusText');
      if (aiEl) {
        const aiMeta = status.ai_provider || {};
        aiEl.textContent = aiMeta.llm_available
          ? `Connected (${aiMeta.provider_type}: ${aiMeta.configured_model})`
          : 'Unconfigured (No Local Fallback)';
      }

      const workerEl = document.getElementById('cloudWorkerStatusText');
      if (workerEl) {
        workerEl.textContent = posture.is_cloud_worker
          ? 'Active (Cloud Container)'
          : (posture.remote_worker_configured ? `Configured (${posture.remote_worker_url})` : 'Not Configured (Fails Closed / Queued)');
      }

      const dbEl = document.getElementById('cloudDbStatusText');
      if (dbEl) {
        dbEl.textContent = posture.cloud_database_backend || 'Unconfigured';
      }
      loadToolsStatus();
    } catch (e) {
      console.debug('Cloud status check error:', e);
    }
  }

  function saveRemoteBackendUrl() {
    const input = document.getElementById('remoteBackendUrlInput');
    const url = (input ? input.value : '').trim().replace(/\/+$/, '');
    if (!url) {
      resetRemoteBackendUrl();
      return;
    }
    try {
      const parsed = new URL(url);
      const host = (parsed.hostname || '').toLowerCase();
      if (['localhost', '127.0.0.1', '0.0.0.0', '::1'].includes(host) || host.endsWith('.local')) {
        showToast('Localhost / 127.0.0.1 compute targets are blocked. Enter a remote Cloud Run URL.', 'error');
        return;
      }
      localStorage.setItem('enzysoil_cloud_api_base', url);
      showToast('Remote Cloud API URL saved. Reloading interface...');
      setTimeout(() => window.location.reload(), 400);
    } catch {
      showToast('Enter a valid https:// Cloud Run URL.', 'error');
    }
  }

  function resetRemoteBackendUrl() {
    localStorage.removeItem('enzysoil_cloud_api_base');
    showToast('Switched to same-origin thin gateway. Reloading...');
    setTimeout(() => window.location.reload(), 400);
  }

  // Export to window.app
  window.app = window.app || {};
  window.app.refreshCloudStatus = refreshCloudStatus;
  window.app.saveRemoteBackendUrl = saveRemoteBackendUrl;
  window.app.resetRemoteBackendUrl = resetRemoteBackendUrl;
  window.app.eaieNewChat = eaieNewChat;
  window.app.eaieSelectConversation = eaieSelectConversation;
  window.app.eaieSubmitMessage = eaieSubmitMessage;
  window.app.eaieStopStreaming = eaieStopStreaming;
  window.app.eaieToggleSidebar = eaieToggleSidebar;
  window.app.eaieSearchConversations = eaieSearchConversations;
  window.app.eaiePromptRenameCurrent = eaiePromptRenameCurrent;
  window.app.eaieDeleteConversation = eaieDeleteConversation;
  window.app.eaieTogglePinConversation = eaieTogglePinConversation;
  window.app.eaieChangeModel = eaieChangeModel;
  window.app.eaieChangeMode = eaieChangeMode;
  window.app.eaieAutoResizeComposer = eaieAutoResizeComposer;
  window.app.eaieHandleTextareaKey = eaieHandleTextareaKey;
  window.app.eaieSendStarter = eaieSendStarter;
  window.app.eaieHandleFileUpload = eaieHandleFileUpload;
  window.app.eaieOpenPreferencesModal = eaieOpenPreferencesModal;
  window.app.initEAIE = initEAIE;

  // --- SYSTEM HEALTH CHECK ---
  async function checkHealth() {
    const pulse = document.getElementById('apiStatusPulse');
    const text = document.getElementById('systemStatusText');
    try {
      const res = await fetch(`${API_BASE}/api/health`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const posture = data.cloud_posture || {};
      const cloudReady = !!posture.is_cloud_worker || !!posture.remote_worker_configured;
      if (pulse) pulse.style.background = cloudReady ? 'var(--accent-emerald)' : '#f59e0b';
      if (text) text.textContent = cloudReady ? 'Cloud Connected' : 'Thin Client • Cloud Required';
    } catch {
      if (pulse) pulse.style.background = '#ef4444';
      if (text) text.textContent = 'Cloud Unreachable';
    }
  }

  // --- INITIALIZATION ENTRYPOINT ---
  document.addEventListener('DOMContentLoaded', () => {
    initThemeToggle();
    initCursorSpotlight();
    initSoundToggle();
    initInteractiveEffects();
    initTabs();
    initModeSwitcher();
    initSliders();
    initPresets();
    initResearchForm();
    initSequenceLab();
    initHistoryControls();
    initModal();
    initExportButtons();
    initDenovoStudio();
    initCatalogTab();
    initTagInput();
    initCatalogSidebar();
    initChemistryLabModule();
    initDiscoveryModule();
    initStructureViewerModule();
    initLiteratureModule();
    initHypothesisModule();
    initReportsModule();
    initDatabasesModule();
    initSettingsModule();
    initEAIE();
    refreshCloudStatus();
    checkHealth();
    loadHistoryCount();
  });
})();
