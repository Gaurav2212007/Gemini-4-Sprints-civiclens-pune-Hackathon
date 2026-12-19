(() => {
  const state = {
    directory: null,
    uploadBlob: null,
    uploadFilename: 'pune-hazard.jpg',
    lat: null,
    lng: null,
    triageResult: null,
    activeLang: 'mr', // default to Marathi tab first, user can switch mr | hi | en
    draftsByLang: { mr: '', hi: '', en: '' },
  };

  // DOM Elements
  const cameraInput = document.getElementById('cameraInput');
  const fileInput = document.getElementById('fileInput');
  const dropZone = document.getElementById('dropZone');
  const uploadEmptyState = document.getElementById('uploadEmptyState');
  const uploadPreviewState = document.getElementById('uploadPreviewState');
  const imagePreview = document.getElementById('imagePreview');
  const imageMetaBadge = document.getElementById('imageMetaBadge');
  const takePhotoBtn = document.getElementById('takePhotoBtn');
  const browsePhotoBtn = document.getElementById('browsePhotoBtn');
  const changePhotoBtn = document.getElementById('changePhotoBtn');

  const localitySelect = document.getElementById('localitySelect');
  const useGpsBtn = document.getElementById('useGpsBtn');
  const gpsBtnLabel = document.getElementById('gpsBtnLabel');
  const gpsStatusBox = document.getElementById('gpsStatusBox');
  const gpsCoordText = document.getElementById('gpsCoordText');
  const gpsWardHintText = document.getElementById('gpsWardHintText');
  const clearGpsBtn = document.getElementById('clearGpsBtn');

  const landmarkInput = document.getElementById('landmarkInput');
  const citizenNoteInput = document.getElementById('citizenNoteInput');
  const triageForm = document.getElementById('triageForm');
  const formErrorBox = document.getElementById('formErrorBox');
  const submitTriageBtn = document.getElementById('submitTriageBtn');
  const submitBtnText = document.getElementById('submitBtnText');
  const resetFormBtn = document.getElementById('resetFormBtn');

  const apiKeyMissingBanner = document.getElementById('apiKeyMissingBanner');
  const modelNameText = document.getElementById('modelNameText');
  const apiStatusDot = document.getElementById('apiStatusDot');

  const idlePlaceholderCard = document.getElementById('idlePlaceholderCard');
  const loadingCard = document.getElementById('loadingCard');
  const loadingStageTitle = document.getElementById('loadingStageTitle');
  const resultCard = document.getElementById('resultCard');

  const emergencyBanner = document.getElementById('emergencyBanner');
  const safetyWarningText = document.getElementById('safetyWarningText');
  const emergencyHelplineButtons = document.getElementById('emergencyHelplineButtons');
  const nonHazardBanner = document.getElementById('nonHazardBanner');

  const agencyBadge = document.getElementById('agencyBadge');
  const categoryBadge = document.getElementById('categoryBadge');
  const hazardTitleText = document.getElementById('hazardTitleText');
  const severityBadge = document.getElementById('severityBadge');
  const severityScoreText = document.getElementById('severityScoreText');

  const deptNameText = document.getElementById('deptNameText');
  const deptNameMrText = document.getElementById('deptNameMrText');
  const slaLabelText = document.getElementById('slaLabelText');
  const wardNameText = document.getElementById('wardNameText');
  const wardNameMrText = document.getElementById('wardNameMrText');
  const wardAddressText = document.getElementById('wardAddressText');
  const wardPhoneText = document.getElementById('wardPhoneText');
  const reportedLocText = document.getElementById('reportedLocText');

  const toEmailText = document.getElementById('toEmailText');
  const ccEmailText = document.getElementById('ccEmailText');
  const routingRationaleText = document.getElementById('routingRationaleText');
  const visualObservationsList = document.getElementById('visualObservationsList');

  const emailSubjectInput = document.getElementById('emailSubjectInput');
  const complaintDraftTextarea = document.getElementById('complaintDraftTextarea');
  const copyDraftBtn = document.getElementById('copyDraftBtn');
  const copyBtnIcon = document.getElementById('copyBtnIcon');
  const copyBtnText = document.getElementById('copyBtnText');
  const mailtoDispatchLink = document.getElementById('mailtoDispatchLink');
  const gmailWebLink = document.getElementById('gmailWebLink');
  const helplinesFooterRow = document.getElementById('helplinesFooterRow');
  const inferenceMetaText = document.getElementById('inferenceMetaText');

  const openDirectoryBtn = document.getElementById('openDirectoryBtn');
  const closeDirectoryBtn = document.getElementById('closeDirectoryBtn');
  const directoryModal = document.getElementById('directoryModal');
  const modalDepartmentsGrid = document.getElementById('modalDepartmentsGrid');
  const modalWardsGrid = document.getElementById('modalWardsGrid');

  function showError(msg) {
    if (!msg) {
      formErrorBox.classList.add('hidden');
      formErrorBox.textContent = '';
      return;
    }
    formErrorBox.textContent = msg;
    formErrorBox.classList.remove('hidden');
  }

  // Client-side image compression (max 1440px JPEG) for rapid mobile 4G/5G uploads
  async function compressImageFile(file) {
    return new Promise((resolve) => {
      const reader = new FileReader();
      reader.onerror = () => resolve({ blob: file, width: 0, height: 0 });
      reader.onload = (ev) => {
        const img = new Image();
        img.onerror = () => resolve({ blob: file, width: 0, height: 0, dataUrl: ev.target.result });
        img.onload = () => {
          const maxDim = 1440;
          let { width, height } = img;
          if (width > maxDim || height > maxDim) {
            if (width >= height) {
              height = Math.round((height * maxDim) / width);
              width = maxDim;
            } else {
              width = Math.round((width * maxDim) / height);
              height = maxDim;
            }
          }
          const canvas = document.createElement('canvas');
          canvas.width = width;
          canvas.height = height;
          const ctx = canvas.getContext('2d');
          ctx.drawImage(img, 0, 0, width, height);
          canvas.toBlob(
            (blob) => {
              if (!blob) {
                resolve({ blob: file, width, height, dataUrl: ev.target.result });
                return;
              }
              resolve({
                blob,
                width,
                height,
                dataUrl: canvas.toDataURL('image/jpeg', 0.86),
              });
            },
            'image/jpeg',
            0.86
          );
        };
        img.src = ev.target.result;
      };
      reader.readAsDataURL(file);
    });
  }

  async function handleSelectedFile(file) {
    if (!file) return;
    showError('');
    if (!file.type.startsWith('image/')) {
      showError('Please choose a valid image file (JPEG, PNG, or WEBP).');
      return;
    }

    const compressed = await compressImageFile(file);
    state.uploadBlob = compressed.blob;
    state.uploadFilename = (file.name ? file.name.replace(/\.[^.]+$/, '') : 'pune-hazard') + '.jpg';

    imagePreview.src = compressed.dataUrl || URL.createObjectURL(compressed.blob);
    const kb = Math.max(1, Math.round(compressed.blob.size / 1024));
    const dimLabel = compressed.width ? `${compressed.width}×${compressed.height} · ` : '';
    imageMetaBadge.textContent = `${dimLabel}${kb} KB ready`;

    uploadEmptyState.classList.add('hidden');
    uploadPreviewState.classList.remove('hidden');
    resetFormBtn.classList.remove('hidden');
  }

  // Wire Photo Upload Interactions
  takePhotoBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    cameraInput.click();
  });
  browsePhotoBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    fileInput.click();
  });
  changePhotoBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    fileInput.click();
  });
  dropZone.addEventListener('click', () => {
    if (!state.uploadBlob) fileInput.click();
  });

  cameraInput.addEventListener('change', (e) => handleSelectedFile(e.target.files[0]));
  fileInput.addEventListener('change', (e) => handleSelectedFile(e.target.files[0]));

  dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('border-orange-500', 'bg-orange-50/40');
  });
  dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('border-orange-500', 'bg-orange-50/40');
  });
  dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('border-orange-500', 'bg-orange-50/40');
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleSelectedFile(e.dataTransfer.files[0]);
    }
  });

  // Quick Pune Locality Chips
  document.querySelectorAll('.loc-chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      const targetLoc = chip.getAttribute('data-loc');
      localitySelect.value = targetLoc;
      showError('');
      document.querySelectorAll('.loc-chip').forEach((c) => {
        c.classList.remove('bg-orange-600', 'text-white', 'border-orange-600');
        c.classList.add('bg-slate-100', 'text-slate-700');
      });
      chip.classList.remove('bg-slate-100', 'text-slate-700');
      chip.classList.add('bg-orange-600', 'text-white', 'border-orange-600');
    });
  });

  localitySelect.addEventListener('change', () => {
    showError('');
    const val = localitySelect.value;
    document.querySelectorAll('.loc-chip').forEach((c) => {
      const active = c.getAttribute('data-loc') === val;
      c.classList.toggle('bg-orange-600', active);
      c.classList.toggle('text-white', active);
      c.classList.toggle('border-orange-600', active);
      c.classList.toggle('bg-slate-100', !active);
      c.classList.toggle('text-slate-700', !active);
    });
  });

  // Browser GPS Resolution
  useGpsBtn.addEventListener('click', () => {
    showError('');
    if (!navigator.geolocation) {
      showError('Browser GPS is not supported on this device. Please pick a Pune locality from the dropdown.');
      return;
    }
    gpsBtnLabel.textContent = 'Locating…';
    useGpsBtn.disabled = true;

    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        state.lat = pos.coords.latitude;
        state.lng = pos.coords.longitude;
        gpsBtnLabel.textContent = 'GPS Active';
        useGpsBtn.disabled = false;

        gpsCoordText.textContent = `📍 GPS: ${state.lat.toFixed(5)}, ${state.lng.toFixed(5)}`;
        gpsWardHintText.textContent = 'Resolving nearest PMC Regional Ward…';
        gpsStatusBox.classList.remove('hidden');

        try {
          const resp = await fetch(`/api/resolve-gps?lat=${encodeURIComponent(state.lat)}&lng=${encodeURIComponent(state.lng)}`);
          if (resp.ok) {
            const data = await resp.json();
            const boundsTag = data.within_pune_bounds ? '' : ' (Outside core PMC limits — nearest ward matched)';
            gpsWardHintText.textContent = `Nearest Ward: ${data.ward_name} (${data.distance_km} km)${boundsTag}`;
            if (!localitySelect.value && data.suggested_locality) {
              localitySelect.value = data.suggested_locality;
            }
          }
        } catch (_) {
          gpsWardHintText.textContent = 'Coordinates attached for Gemini ward routing.';
        }
      },
      (err) => {
        gpsBtnLabel.textContent = 'Use Browser GPS';
        useGpsBtn.disabled = false;
        showError(`Could not read GPS (${err.message}). Please choose a Pune locality from the list.`);
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
    );
  });

  clearGpsBtn.addEventListener('click', () => {
    state.lat = null;
    state.lng = null;
    gpsStatusBox.classList.add('hidden');
    gpsBtnLabel.textContent = 'Use Browser GPS';
  });

  resetFormBtn.addEventListener('click', () => {
    state.uploadBlob = null;
    state.lat = null;
    state.lng = null;
    triageForm.reset();
    cameraInput.value = '';
    fileInput.value = '';
    uploadPreviewState.classList.add('hidden');
    uploadEmptyState.classList.remove('hidden');
    gpsStatusBox.classList.add('hidden');
    gpsBtnLabel.textContent = 'Use Browser GPS';
    resetFormBtn.classList.add('hidden');
    showError('');
    document.querySelectorAll('.loc-chip').forEach((c) => {
      c.classList.remove('bg-orange-600', 'text-white', 'border-orange-600');
      c.classList.add('bg-slate-100', 'text-slate-700');
    });
  });

  // Update mailto: & Gmail Web links dynamically whenever tab or draft text changes
  function refreshDispatchLinks() {
    if (!state.triageResult) return;
    const to = state.triageResult.to_email || '';
    const cc = state.triageResult.cc_email || '';
    const subject = emailSubjectInput.value.trim();
    const fullBody = complaintDraftTextarea.value;

    // Keep mailto URI under safe ~1850 byte threshold across mobile/desktop mail clients
    let mailtoBody = fullBody;
    if (encodeURIComponent(mailtoBody).length > 1550) {
      mailtoBody = fullBody.slice(0, 900) + '\n\n[Full complaint copied to clipboard — paste if truncated]';
    }

    const mailtoHref =
      `mailto:${encodeURIComponent(to)}` +
      `?cc=${encodeURIComponent(cc)}` +
      `&subject=${encodeURIComponent(subject)}` +
      `&body=${encodeURIComponent(mailtoBody)}`;
    mailtoDispatchLink.setAttribute('href', mailtoHref);

    const gmailHref =
      `https://mail.google.com/mail/?view=cm&fs=1` +
      `&to=${encodeURIComponent(to)}` +
      `&cc=${encodeURIComponent(cc)}` +
      `&su=${encodeURIComponent(subject)}` +
      `&body=${encodeURIComponent(mailtoBody)}`;
    gmailWebLink.setAttribute('href', gmailHref);
  }

  function setActiveLanguageTab(lang) {
    state.activeLang = lang;
    document.querySelectorAll('.lang-tab').forEach((btn) => {
      const isSelected = btn.getAttribute('data-lang') === lang;
      btn.classList.toggle('bg-slate-900', isSelected);
      btn.classList.toggle('text-white', isSelected);
      btn.classList.toggle('shadow-sm', isSelected);
      btn.classList.toggle('text-slate-700', !isSelected);
    });
    complaintDraftTextarea.value = state.draftsByLang[lang] || '';
    refreshDispatchLinks();
  }

  document.querySelectorAll('.lang-tab').forEach((btn) => {
    btn.addEventListener('click', () => {
      // Save any manual user edits in current language tab before switching
      state.draftsByLang[state.activeLang] = complaintDraftTextarea.value;
      setActiveLanguageTab(btn.getAttribute('data-lang'));
    });
  });

  complaintDraftTextarea.addEventListener('input', () => {
    state.draftsByLang[state.activeLang] = complaintDraftTextarea.value;
    refreshDispatchLinks();
  });

  emailSubjectInput.addEventListener('input', refreshDispatchLinks);

  async function copyActiveDraftToClipboard(showFeedback = true) {
    const subject = emailSubjectInput.value.trim();
    const body = complaintDraftTextarea.value.trim();
    const textToCopy = `Subject: ${subject}\nTo: ${state.triageResult?.to_email || ''}\nCC: ${state.triageResult?.cc_email || ''}\n\n${body}`;
    try {
      await navigator.clipboard.writeText(textToCopy);
      if (showFeedback) {
        copyBtnIcon.textContent = '✅';
        copyBtnText.textContent = 'Copied!';
        setTimeout(() => {
          copyBtnIcon.textContent = '📋';
          copyBtnText.textContent = 'Copy Draft';
        }, 2000);
      }
    } catch (_) {
      complaintDraftTextarea.select();
      document.execCommand('copy');
    }
  }

  copyDraftBtn.addEventListener('click', () => copyActiveDraftToClipboard(true));
  mailtoDispatchLink.addEventListener('click', () => {
    // Also copy full draft to clipboard so nothing is ever lost on strict mobile URI limits
    copyActiveDraftToClipboard(false);
  });

  function getSeverityStyles(severity) {
    switch (severity) {
      case 'CRITICAL':
        return 'bg-red-600 text-white ring-2 ring-red-400';
      case 'HIGH':
        return 'bg-orange-500 text-white';
      case 'MEDIUM':
        return 'bg-amber-400 text-slate-950';
      default:
        return 'bg-emerald-500 text-white';
    }
  }

  function getAgencyStyles(agency) {
    if (agency === 'MSEDCL') return 'bg-red-600 text-white';
    if (agency === 'PUNE_TRAFFIC_POLICE' || agency === 'JOINT_PMC_TRAFFIC') return 'bg-indigo-600 text-white';
    return 'bg-orange-500 text-white';
  }

  function renderTriageResult(data) {
    state.triageResult = data;
    state.draftsByLang = {
      mr: data.complaint_mr || '',
      hi: data.complaint_hi || '',
      en: data.complaint_en || '',
    };

    // Non-hazard check
    nonHazardBanner.classList.toggle('hidden', Boolean(data.is_valid_civic_hazard));

    // High-risk Emergency Safety Banner
    const showEmergency = Boolean(
      data.is_valid_civic_hazard &&
      (data.is_emergency || data.severity === 'CRITICAL' || (data.severity === 'HIGH' && data.safety_warning))
    );
    emergencyBanner.classList.toggle('hidden', !showEmergency);
    if (showEmergency) {
      safetyWarningText.textContent =
        data.safety_warning ||
        'Maintain a safe perimeter around this hazard and alert emergency response immediately if pedestrians or vehicles are at risk.';
      emergencyHelplineButtons.innerHTML = '';
      (data.recommended_helplines || []).forEach((hl) => {
        const a = document.createElement('a');
        a.href = hl.tel_uri;
        a.className =
          'inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white text-red-950 hover:bg-red-100 text-xs font-extrabold shadow-xs transition';
        a.textContent = `📞 Call ${hl.label}: ${hl.number}`;
        emergencyHelplineButtons.appendChild(a);
      });
    }

    // Header Badges & Titles
    agencyBadge.className = `px-2.5 py-0.5 rounded-md text-[11px] font-extrabold uppercase tracking-wide ${getAgencyStyles(data.agency)}`;
    agencyBadge.textContent = data.agency_badge;
    categoryBadge.textContent = data.hazard_category_label;
    hazardTitleText.textContent = data.hazard_title;

    severityBadge.className = `px-3.5 py-1.5 rounded-xl text-xs font-extrabold uppercase tracking-wider ${getSeverityStyles(data.severity)}`;
    severityBadge.textContent = data.severity;
    severityScoreText.textContent = `${data.severity_score} / 10`;

    // Department & Ward Jurisdiction
    deptNameText.textContent = data.department_name;
    deptNameMrText.textContent = data.department_name_mr;
    slaLabelText.textContent = data.sla_label;

    wardNameText.textContent = `Ward #${data.ward_number}: ${data.ward_name}`;
    wardNameMrText.textContent = data.ward_name_mr;
    wardAddressText.textContent = data.ward_address;
    wardPhoneText.textContent = `☎️ ${data.ward_phone}`;
    reportedLocText.textContent = `📍 ${data.reported_location_display}${data.gps_coordinates ? ` (${data.gps_coordinates})` : ''}`;

    toEmailText.textContent = data.to_email;
    ccEmailText.textContent = data.cc_email;
    routingRationaleText.textContent = data.routing_rationale;

    // Visual Observations
    visualObservationsList.innerHTML = '';
    (data.visual_observations || []).forEach((obs) => {
      const li = document.createElement('li');
      li.className = 'flex items-start gap-2 bg-slate-50 border border-slate-200/80 rounded-lg px-3 py-2 text-xs sm:text-sm';
      li.innerHTML = `<span class="text-orange-600 font-bold mt-0.5">▸</span><span></span>`;
      li.querySelector('span:last-child').textContent = obs;
      visualObservationsList.appendChild(li);
    });

    // Subject & Language Tab
    emailSubjectInput.value = data.email_subject || '';
    setActiveLanguageTab(state.activeLang || 'mr');

    // Footer Helplines & Telemetry
    helplinesFooterRow.innerHTML = '';
    (data.recommended_helplines || []).forEach((hl) => {
      const link = document.createElement('a');
      link.href = hl.tel_uri;
      link.className = 'px-2 py-0.5 rounded bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold transition';
      link.textContent = `${hl.label}: ${hl.number}`;
      helplinesFooterRow.appendChild(link);
    });
    inferenceMetaText.textContent = `${data.model_used} · ${(data.latency_ms / 1000).toFixed(1)}s`;

    idlePlaceholderCard.classList.add('hidden');
    loadingCard.classList.add('hidden');
    resultCard.classList.remove('hidden');

    if (window.innerWidth < 1024) {
      resultCard.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  // Submit Handler
  triageForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    showError('');

    if (!state.uploadBlob) {
      showError('Please snap or upload a street hazard photo first.');
      return;
    }

    const locality = localitySelect.value.trim();
    if (!locality && (state.lat === null || state.lng === null)) {
      showError('Please pick a Pune locality or click "Use Browser GPS" so we can determine ward jurisdiction.');
      return;
    }

    const formData = new FormData();
    formData.append('image', state.uploadBlob, state.uploadFilename);
    formData.append('locality', locality);
    if (landmarkInput.value.trim()) formData.append('landmark', landmarkInput.value.trim());
    if (citizenNoteInput.value.trim()) formData.append('citizen_note', citizenNoteInput.value.trim());
    if (state.lat !== null && state.lng !== null) {
      formData.append('lat', String(state.lat));
      formData.append('lng', String(state.lng));
    }

    submitTriageBtn.disabled = true;
    submitBtnText.textContent = 'Calling Live Gemini 4 API…';
    idlePlaceholderCard.classList.add('hidden');
    resultCard.classList.add('hidden');
    loadingCard.classList.remove('hidden');

    const stages = [
      'Inspecting street photo with Gemini 4…',
      'Resolving PMC 15-Ward / MSEDCL / Traffic Police jurisdiction…',
      'Drafting formal Marathi, Hindi & English complaints…',
    ];
    let stageIdx = 0;
    loadingStageTitle.textContent = stages[0];
    const stageTimer = setInterval(() => {
      stageIdx = (stageIdx + 1) % stages.length;
      loadingStageTitle.textContent = stages[stageIdx];
    }, 1800);

    try {
      const resp = await fetch('/api/triage', {
        method: 'POST',
        body: formData,
      });
      const payload = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        throw new Error(payload.detail || `Server error (${resp.status})`);
      }
      renderTriageResult(payload);
    } catch (err) {
      loadingCard.classList.add('hidden');
      if (state.triageResult) {
        resultCard.classList.remove('hidden');
      } else {
        idlePlaceholderCard.classList.remove('hidden');
      }
      showError(err.message || 'Failed to analyze street hazard. Please check your connection and try again.');
    } finally {
      clearInterval(stageTimer);
      submitTriageBtn.disabled = false;
      submitBtnText.textContent = 'Analyze Hazard & Route Complaint';
    }
  });

  // Load Pune Civic Directory on Startup
  async function initDirectory() {
    try {
      const resp = await fetch('/api/directory');
      if (!resp.ok) return;
      const data = await resp.json();
      state.directory = data;

      modelNameText.textContent = `${data.model} · Live`;
      if (!data.api_key_configured) {
        apiKeyMissingBanner.classList.remove('hidden');
        apiStatusDot.classList.remove('bg-emerald-400');
        apiStatusDot.classList.add('bg-amber-400');
      }

      // Populate Locality Dropdown grouped by all 15 PMC Regional Wards
      (data.wards || []).forEach((ward) => {
        const group = document.createElement('optgroup');
        group.label = `Ward #${ward.ward_number}: ${ward.ward_name}`;
        (ward.localities || []).forEach((loc) => {
          const opt = document.createElement('option');
          opt.value = loc;
          opt.textContent = `${loc} (${ward.ward_name.replace(' Regional Ward Office', '')})`;
          group.appendChild(opt);
        });
        localitySelect.appendChild(group);
      });

      // Populate Reference Modal
      modalDepartmentsGrid.innerHTML = '';
      Object.values(data.departments || {}).forEach((dept) => {
        const card = document.createElement('div');
        card.className = 'p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1';
        card.innerHTML = `
          <div class="flex items-center justify-between gap-2">
            <span class="font-bold text-slate-900 text-xs">${dept.name}</span>
            <span class="px-2 py-0.5 rounded bg-orange-100 text-orange-900 font-bold text-[10px]">${dept.agency}</span>
          </div>
          <div class="text-[11px] text-slate-600 font-mono">${dept.email}</div>
          <div class="text-[11px] text-emerald-800 font-semibold">SLA: ${dept.sla_label} · Helpline: ${dept.helpline}</div>
        `;
        modalDepartmentsGrid.appendChild(card);
      });

      modalWardsGrid.innerHTML = '';
      (data.wards || []).forEach((w) => {
        const card = document.createElement('div');
        card.className = 'p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1';
        card.innerHTML = `
          <div class="font-bold text-slate-900 text-xs">#${w.ward_number} · ${w.ward_name}</div>
          <div class="text-[11px] text-slate-600 deva-text">${w.ward_name_mr}</div>
          <div class="text-[11px] font-mono text-blue-800">${w.email} · ${w.phone}</div>
          <div class="text-[11px] text-slate-500">Areas: ${(w.localities || []).join(', ')}</div>
        `;
        modalWardsGrid.appendChild(card);
      });
    } catch (err) {
      console.error('Failed to load Pune directory:', err);
    }
  }

  openDirectoryBtn.addEventListener('click', () => directoryModal.classList.remove('hidden'));
  closeDirectoryBtn.addEventListener('click', () => directoryModal.classList.add('hidden'));
  directoryModal.addEventListener('click', (e) => {
    if (e.target === directoryModal) directoryModal.classList.add('hidden');
  });

  initDirectory();
})();
