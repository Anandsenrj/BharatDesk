const INDIAN_STATES = [
  "All", "Uttar Pradesh", "Bihar", "Maharashtra", "Madhya Pradesh", "Rajasthan",
  "Delhi", "Haryana", "Uttarakhand", "West Bengal", "Tamil Nadu", "Karnataka",
  "Gujarat", "Odisha", "Jharkhand", "Punjab", "Assam", "Andhra Pradesh", "Telangana"
];

const QUALIFICATIONS = ["8th", "10th", "12th", "Diploma/ITI", "Graduate", "Post-Graduate"];
const CATEGORIES = ["General", "OBC", "SC", "ST", "EWS"];
const GENDERS = ["Male", "Female", "Other"];
const OCCUPATIONS = ["Student", "Job Seeker", "Farmer", "MSME / Business", "Homemaker"];
const ALL_DOCUMENTS = [
  "Aadhaar Card", "Income Certificate", "Caste Certificate", "Domicile Certificate",
  "10th Marksheet", "12th Marksheet", "Graduation Degree", "Bank Passbook",
  "PAN Card", "Land Record", "Passport Photo"
];

const state = {
  lang: localStorage.getItem("bd_lang") || "en",
  token: localStorage.getItem("bd_token") || "",
  user: null,
  authConfig: { auth_provider: "demo", demo_otp_mode: true, firebase_config: null },
  firebaseConfirmation: null,
  recaptchaVerifier: null,
  activeTab: "home",
  activeModule: "all",
  urgentOnly: false,
  eligibleOnly: false,
  opportunities: [],
  matchesData: null,
  savedItems: [],
  searchTimer: null,
};

function t(key) {
  const dict = window.BHARATDESK_I18N[state.lang] || window.BHARATDESK_I18N.en;
  return dict[key] || window.BHARATDESK_I18N.en[key] || key;
}

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 3200);
}

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (state.token) {
    headers["Authorization"] = `Bearer ${state.token}`;
  }
  const res = await fetch(path, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Request failed");
  }
  return data;
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function moduleLabel(mod) {
  const map = {
    govt_jobs: t("modJobs"),
    scholarships: t("modScholarships"),
    loans_msme: t("modLoans"),
    schemes: t("modSchemes"),
    women: t("modWomen"),
  };
  return map[mod] || mod;
}

function setLanguage(lang) {
  state.lang = lang;
  localStorage.setItem("bd_lang", lang);
  document.querySelectorAll(".lang-switch button").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.lang === lang);
  });
  applyTranslations();
  if (state.user && state.token) {
    api("/api/profile", { method: "PUT", body: JSON.stringify({ language: lang }) }).catch(() => {});
  }
  refreshCurrentTab();
}

function applyTranslations() {
  document.getElementById("brandTitle").textContent = t("appName");
  document.getElementById("brandTagline").textContent = t("tagline");
  document.getElementById("heroTitle").textContent = t("heroTitle");
  document.getElementById("heroSubtitle").textContent = t("heroSubtitle");
  document.getElementById("heroCheckMatchBtn").textContent = t("ctaCheckMatch");
  document.getElementById("heroDemoStudentBtn").textContent = t("ctaDemoStudent");
  document.getElementById("heroDemoAdminBtn").textContent = t("ctaDemoAdmin");
  document.getElementById("searchInput").placeholder = t("searchPlaceholder");
  document.getElementById("urgentChipLabel").textContent = t("filterUrgent");
  document.getElementById("eligibleChipLabel").textContent = t("filterEligibleOnly");
  document.getElementById("matchesTitle").textContent = t("matchesTitle");
  document.getElementById("matchesSubtitle").textContent = t("matchesSubtitle");
  document.getElementById("savedTitle").textContent = t("savedTitle");
  document.getElementById("savedSubtitle").textContent = t("savedSubtitle");
  document.getElementById("profileTitle").textContent = t("profileTitle");
  document.getElementById("profileSubtitle").textContent = t("profileSubtitle");
  document.getElementById("adminTitle").textContent = t("adminTitle");
  document.getElementById("adminSubtitle").textContent = t("adminSubtitle");
  document.getElementById("adminAddBtn").textContent = t("addOppBtn");
  document.getElementById("otpModalTitle").textContent = t("otpModalTitle");
  document.getElementById("otpStep1Desc").textContent = t("otpStep1Desc");
  document.getElementById("sendOtpBtn").textContent = t("sendOtpBtn");
  document.getElementById("verifyOtpBtn").textContent = t("verifyOtpBtn");

  const navMap = {
    home: t("navHome"),
    matches: t("navMatches"),
    saved: t("navSaved"),
    profile: t("navProfile"),
    admin: t("navAdmin"),
  };
  document.querySelectorAll(".desktop-nav button").forEach((b) => {
    b.textContent = navMap[b.dataset.tab] || b.textContent;
  });
  document.querySelectorAll(".bottom-nav button").forEach((b) => {
    const lbl = b.querySelector(".lbl");
    if (lbl) lbl.textContent = navMap[b.dataset.tab] || lbl.textContent;
  });

  renderAuthHeader();
  renderModulePills();
  populateFilterDropdowns();
}

function renderAuthHeader() {
  const btn = document.getElementById("authActionBtn");
  if (state.user) {
    const shortName = state.user.name ? state.user.name.split(" ")[0] : state.user.phone.slice(-4);
    btn.textContent = `${shortName} (${t("logoutBtn")})`;
    btn.className = "btn btn-outline btn-sm";
  } else {
    btn.textContent = t("loginBtn");
    btn.className = "btn btn-primary btn-sm";
  }
}

function handleAuthHeaderClick() {
  if (state.user) {
    state.token = "";
    state.user = null;
    localStorage.removeItem("bd_token");
    renderAuthHeader();
    showToast("Logged out");
    refreshCurrentTab();
  } else {
    openModal("otpModal");
  }
}

function renderModulePills() {
  const modules = [
    { id: "all", label: t("modAll"), stage: "" },
    { id: "govt_jobs", label: t("modJobs"), stage: "Stage 1" },
    { id: "scholarships", label: t("modScholarships"), stage: "Stage 1" },
    { id: "loans_msme", label: t("modLoans"), stage: "Stage 2" },
    { id: "schemes", label: t("modSchemes"), stage: "Stage 2" },
    { id: "women", label: t("modWomen"), stage: "Stage 2" },
  ];
  document.getElementById("modulePills").innerHTML = modules
    .map(
      (m) => `
      <button class="pill ${state.activeModule === m.id ? "active" : ""}" onclick="selectModule('${m.id}')">
        <span>${escapeHtml(m.label)}</span>
        ${m.stage ? `<span class="stage-tag">${m.stage}</span>` : ""}
      </button>`
    )
    .join("");
}

function populateFilterDropdowns() {
  const stateEl = document.getElementById("stateFilter");
  const prevState = stateEl.value || "All";
  stateEl.innerHTML = INDIAN_STATES.map((s) =>
    `<option value="${s}" ${s === prevState ? "selected" : ""}>${s === "All" ? t("filterStateAll") : s}</option>`
  ).join("");

  const qualEl = document.getElementById("qualFilter");
  const prevQual = qualEl.value || "All";
  qualEl.innerHTML = ["All", ...QUALIFICATIONS]
    .map((q) => `<option value="${q}" ${q === prevQual ? "selected" : ""}>${q === "All" ? t("filterQualAll") : q}</option>`)
    .join("");
}

function selectModule(mod) {
  state.activeModule = mod;
  renderModulePills();
  loadOpportunities();
}

function toggleFilterChip(kind) {
  if (kind === "urgent") {
    state.urgentOnly = !state.urgentOnly;
    document.getElementById("urgentChip").classList.toggle("active", state.urgentOnly);
  } else if (kind === "eligible") {
    if (!state.user) {
      showToast("Login or click 'Try Demo Student' first to filter by your eligibility.");
      return;
    }
    state.eligibleOnly = !state.eligibleOnly;
    document.getElementById("eligibleChip").classList.toggle("active", state.eligibleOnly);
  }
  loadOpportunities();
}

function debouncedLoadHome() {
  clearTimeout(state.searchTimer);
  state.searchTimer = setTimeout(loadOpportunities, 220);
}

function switchTab(tab) {
  state.activeTab = tab;
  ["home", "matches", "saved", "profile", "admin"].forEach((id) => {
    document.getElementById(`tab-${id}`).classList.toggle("hidden", id !== tab);
  });
  document.querySelectorAll("[data-tab]").forEach((el) => {
    el.classList.toggle("active", el.dataset.tab === tab);
  });
  refreshCurrentTab();
}

function refreshCurrentTab() {
  if (state.activeTab === "home") loadOpportunities();
  else if (state.activeTab === "matches") loadMatches();
  else if (state.activeTab === "saved") loadSaved();
  else if (state.activeTab === "profile") renderProfileForm();
  else if (state.activeTab === "admin") loadAdminPanel();
}

function deadlineBadge(opp) {
  if (opp.deadline === "Rolling") return `<span class="badge badge-blue">♾️ ${t("rolling")}</span>`;
  if (opp.days_left === null) return `<span class="badge badge-gray">${escapeHtml(opp.deadline)}</span>`;
  if (opp.days_left < 0) return `<span class="badge badge-red">${t("expired")}</span>`;
  if (opp.days_left <= 7) return `<span class="badge badge-red">🔥 ${opp.days_left} ${t("daysLeft")}</span>`;
  if (opp.days_left <= 15) return `<span class="badge badge-amber">⏰ ${opp.days_left} ${t("daysLeft")}</span>`;
  return `<span class="badge badge-gray">📅 ${opp.days_left} ${t("daysLeft")}</span>`;
}

function eligibilityBadge(el) {
  if (el.status === "eligible") {
    if (el.ready_to_apply) return `<span class="badge badge-green">✅ ${t("statusEligible")} • ${t("readyToApply")}</span>`;
    return `<span class="badge badge-green">✅ ${t("statusEligible")} (${el.missing_documents.length} ${t("missingDocsLabel")})</span>`;
  }
  if (el.status === "almost_eligible") return `<span class="badge badge-amber">⚡ ${t("statusAlmost")}</span>`;
  if (el.status === "not_eligible") return `<span class="badge badge-red">✖ ${t("statusNotEligible")}</span>`;
  return `<span class="badge badge-blue">🎯 ${t("statusProfileNeeded")}</span>`;
}

function renderOpportunityCard(opp, showDetailedReasons = false) {
  const title = state.lang === "hi" && opp.title_hi ? opp.title_hi : opp.title;
  const summary = state.lang === "hi" && opp.summary_hi ? opp.summary_hi : opp.summary;
  const el = opp.eligibility;

  let reasonHtml = "";
  if (showDetailedReasons || el.status === "eligible") {
    if (el.reasons && el.reasons.length) {
      reasonHtml = `
        <div class="reasons-box">
          <strong>${t("whyYouQualify")}:</strong>
          <ul>${el.reasons.slice(0, 3).map((r) => `<li>${escapeHtml(r)}</li>`).join("")}</ul>
        </div>`;
    }
  } else if (showDetailedReasons && el.failed_reasons && el.failed_reasons.length) {
    reasonHtml = `
      <div class="reasons-box gap">
        <strong>${t("whyNotEligible")}:</strong>
        <ul>${el.failed_reasons.map((r) => `<li>${escapeHtml(r)}</li>`).join("")}</ul>
      </div>`;
  }

  const missingHtml =
    state.user && el.status === "eligible" && el.missing_documents.length > 0
      ? `<div class="docs-strip"><span class="badge badge-amber">📄 ${t("missingDocsLabel")}: ${escapeHtml(el.missing_documents.join(", "))}</span></div>`
      : "";

  return `
    <article class="card">
      <div>
        <div class="card-top">
          <div class="badge-row">
            <span class="badge ${opp.stage === "stage_1" ? "badge-blue" : "badge-orange"}">
              ${opp.stage === "stage_1" ? t("stage1Badge") : t("stage2Badge")}
            </span>
            <span class="badge badge-gray">${escapeHtml(moduleLabel(opp.module))}</span>
          </div>
          ${deadlineBadge(opp)}
        </div>
        <div style="margin: 10px 0 8px;">${eligibilityBadge(el)}</div>
        <h3>${escapeHtml(title)}</h3>
        <div class="card-org">${escapeHtml(opp.organization)}</div>
        <p class="card-summary">${escapeHtml(summary)}</p>
      </div>
      <div style="display:grid; gap:10px;">
        ${reasonHtml}
        ${missingHtml}
        <div class="card-footer">
          <button class="btn btn-primary btn-sm" onclick="openDetailModal(${opp.id})">View & Match Check</button>
          <button class="btn ${opp.is_saved ? "btn-accent" : "btn-outline"} btn-sm" onclick="toggleSave(${opp.id}, ${opp.is_saved})">
            ${opp.is_saved ? "🔖 " + t("savedBtn") : "📑 " + t("saveBtn")}
          </button>
        </div>
      </div>
    </article>`;
}

async function loadOpportunities() {
  const params = new URLSearchParams();
  if (state.activeModule !== "all") params.set("module", state.activeModule);
  const search = document.getElementById("searchInput").value.trim();
  const st = document.getElementById("stateFilter").value;
  const qual = document.getElementById("qualFilter").value;
  if (search) params.set("search", search);
  if (st && st !== "All") params.set("state", st);
  if (qual && qual !== "All") params.set("qualification", qual);
  if (state.urgentOnly) params.set("urgent_only", "true");
  if (state.eligibleOnly) params.set("eligible_only", "true");
  params.set("lang", state.lang);

  try {
    const data = await api(`/api/opportunities?${params.toString()}`);
    state.opportunities = data.items;
    document.getElementById("statTotal").textContent = data.count;
    const urgentCount = data.items.filter((i) => i.days_left !== null && i.days_left >= 0 && i.days_left <= 15).length;
    document.getElementById("statUrgent").textContent = urgentCount;
    if (state.user) {
      const matchedCount = data.items.filter((i) => i.eligibility.status === "eligible").length;
      document.getElementById("statMatched").textContent = matchedCount;
    } else {
      document.getElementById("statMatched").textContent = "Login";
    }

    const grid = document.getElementById("homeGrid");
    if (data.items.length === 0) {
      grid.innerHTML = `<div class="panel" style="grid-column:1/-1; text-align:center;">No opportunities match these filters. Try clearing search or filters.</div>`;
    } else {
      grid.innerHTML = data.items.map((o) => renderOpportunityCard(o, false)).join("");
    }
  } catch (err) {
    showToast(err.message);
  }
}

async function loadMatches() {
  const container = document.getElementById("matchesContent");
  if (!state.user) {
    container.innerHTML = `
      <div class="panel" style="text-align:center; padding:32px;">
        <h3>${t("profilePromptTitle")}</h3>
        <p style="color:var(--text-muted); margin: 8px auto 16px; max-width:520px;">${t("profilePromptDesc")}</p>
        <div style="display:flex; justify-content:center; gap:10px; flex-wrap:wrap;">
          <button class="btn btn-primary" onclick="openModal('otpModal')">${t("loginBtn")}</button>
          <button class="btn btn-accent" onclick="demoLogin('student')">${t("ctaDemoStudent")}</button>
        </div>
      </div>`;
    return;
  }

  try {
    const data = await api(`/api/matches?lang=${state.lang}`);
    state.matchesData = data;
    if (data.profile_completion < 60) {
      container.innerHTML = `
        <div class="panel" style="border-color: var(--accent); background: var(--accent-soft); margin-bottom:16px;">
          <h3>${t("profilePromptTitle")} (${data.profile_completion}%)</h3>
          <p style="margin:6px 0 12px;">${t("profilePromptDesc")}</p>
          <button class="btn btn-accent btn-sm" onclick="switchTab('profile')">${t("goToProfile")}</button>
        </div>`;
    } else {
      container.innerHTML = "";
    }

    container.innerHTML += `
      <div class="panel" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
        <div>
          <strong>✅ ${data.eligible_count} Eligible Opportunities</strong>
          <span style="color:var(--text-muted); font-size:13px; display:block;">Profile Completion: ${data.profile_completion}% • State: ${escapeHtml(state.user.state || "—")} • Category: ${escapeHtml(state.user.category || "—")}</span>
        </div>
        <button class="btn btn-outline btn-sm" onclick="switchTab('profile')">Update Profile / Docs</button>
      </div>
      <div class="cards-grid">${data.eligible.map((o) => renderOpportunityCard(o, true)).join("")}</div>
    `;

    if (data.not_eligible.length > 0) {
      container.innerHTML += `
        <details style="margin-top:24px;">
          <summary style="cursor:pointer; font-weight:700; color:var(--text-muted); padding:10px 0;">
            Show Not Eligible Opportunities (${data.not_eligible.length}) with exact reasons
          </summary>
          <div class="cards-grid" style="margin-top:12px;">
            ${data.not_eligible.map((o) => renderOpportunityCard(o, true)).join("")}
          </div>
        </details>`;
    }
  } catch (err) {
    showToast(err.message);
  }
}

async function loadSaved() {
  const container = document.getElementById("savedContent");
  if (!state.user) {
    container.innerHTML = `
      <div class="panel" style="text-align:center; padding:32px;">
        <p style="margin-bottom:14px;">Sign in with Phone OTP or Demo Student to manage saved items & deadline reminders.</p>
        <button class="btn btn-primary" onclick="openModal('otpModal')">${t("loginBtn")}</button>
      </div>`;
    return;
  }

  try {
    const data = await api(`/api/saved?lang=${state.lang}`);
    if (data.items.length === 0) {
      container.innerHTML = `<div class="panel" style="text-align:center; padding:32px;">${t("savedEmpty")}</div>`;
      return;
    }

    container.innerHTML = `<div class="cards-grid">${data.items
      .map((opp) => {
        const title = state.lang === "hi" && opp.title_hi ? opp.title_hi : opp.title;
        const meta = opp.saved_meta || { reminder_days: 3, application_status: "saved" };
        return `
          <div class="card">
            <div>
              <div class="card-top">
                <span class="badge badge-blue">${escapeHtml(moduleLabel(opp.module))}</span>
                ${deadlineBadge(opp)}
              </div>
              <h3 style="margin-top:10px;">${escapeHtml(title)}</h3>
              <div class="card-org">${escapeHtml(opp.organization)}</div>
              <div class="field" style="margin-top:10px;">
                <label>${t("reminderLabel")}</label>
                <select class="select" onchange="updateReminder(${opp.id}, this.value, '${meta.application_status}')">
                  <option value="7" ${meta.reminder_days === 7 ? "selected" : ""}>7 days before</option>
                  <option value="3" ${meta.reminder_days === 3 ? "selected" : ""}>3 days before</option>
                  <option value="1" ${meta.reminder_days === 1 ? "selected" : ""}>1 day before</option>
                  <option value="0" ${meta.reminder_days === 0 ? "selected" : ""}>Reminder Off</option>
                </select>
              </div>
              <div class="field" style="margin-top:8px;">
                <label>Application Status</label>
                <select class="select" onchange="updateReminder(${opp.id}, ${meta.reminder_days}, this.value)">
                  <option value="saved" ${meta.application_status === "saved" ? "selected" : ""}>Saved</option>
                  <option value="preparing_docs" ${meta.application_status === "preparing_docs" ? "selected" : ""}>Preparing Documents</option>
                  <option value="applied" ${meta.application_status === "applied" ? "selected" : ""}>Applied ✅</option>
                </select>
              </div>
            </div>
            <div class="card-footer">
              <button class="btn btn-primary btn-sm" onclick="openDetailModal(${opp.id})">Details</button>
              <button class="btn btn-outline btn-sm" onclick="toggleSave(${opp.id}, true)">Remove</button>
            </div>
          </div>`;
      })
      .join("")}</div>`;
  } catch (err) {
    showToast(err.message);
  }
}

async function updateReminder(oppId, reminderDays, appStatus) {
  try {
    await api(`/api/saved/${oppId}`, {
      method: "POST",
      body: JSON.stringify({ reminder_days: Number(reminderDays), application_status: appStatus }),
    });
    showToast("Reminder & status updated");
  } catch (err) {
    showToast(err.message);
  }
}

async function toggleSave(oppId, currentlySaved) {
  if (!state.user) {
    openModal("otpModal");
    showToast("Please login first to save & set reminders.");
    return;
  }
  try {
    if (currentlySaved) {
      await api(`/api/saved/${oppId}`, { method: "DELETE" });
      showToast("Removed from Saved");
    } else {
      await api(`/api/saved/${oppId}`, { method: "POST", body: JSON.stringify({ reminder_days: 3 }) });
      showToast("Saved with 3-day deadline reminder!");
    }
    refreshCurrentTab();
  } catch (err) {
    showToast(err.message);
  }
}

function renderProfileForm() {
  const container = document.getElementById("profileContent");
  if (!state.user) {
    document.getElementById("profilePctBadge").textContent = "0% Complete";
    document.getElementById("profileProgressFill").style.width = "0%";
    container.innerHTML = `
      <div style="text-align:center; padding:24px;">
        <p style="margin-bottom:14px;">Sign in with your mobile number (or try Demo Student) to create your eligibility profile.</p>
        <div style="display:flex; justify-content:center; gap:10px; flex-wrap:wrap;">
          <button class="btn btn-primary" onclick="openModal('otpModal')">${t("loginBtn")}</button>
          <button class="btn btn-accent" onclick="demoLogin('student')">${t("ctaDemoStudent")}</button>
        </div>
      </div>`;
    return;
  }

  const u = state.user;
  document.getElementById("profilePctBadge").textContent = `${u.profile_completion}% Complete`;
  document.getElementById("profileProgressFill").style.width = `${u.profile_completion}%`;

  const userDocs = new Set(u.documents || []);
  container.innerHTML = `
    <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px; margin-top:10px; padding:10px 12px; background:var(--emerald-soft); border-radius:10px;">
      <span style="font-size:13px; font-weight:700; color:#065F46;">✔ Verified Mobile: ${escapeHtml(u.phone)}</span>
      <span style="font-size:12px; color:#065F46;">Saved automatically to your account</span>
    </div>
    <form onsubmit="saveProfile(event)" style="display:grid; gap:16px; margin-top:14px;">
      <div class="form-grid">
        <div class="field">
          <label>Full Name</label>
          <input id="pfName" class="input" type="text" value="${escapeHtml(u.name || "")}" placeholder="e.g. Aarav Verma" />
        </div>
        <div class="field">
          <label>Age (Years)</label>
          <input id="pfAge" class="input" type="number" min="12" max="90" value="${u.age ?? ""}" placeholder="e.g. 21" />
        </div>
        <div class="field">
          <label>Domicile State</label>
          <select id="pfState" class="select">
            <option value="">Select State</option>
            ${INDIAN_STATES.filter((s) => s !== "All")
              .map((s) => `<option value="${s}" ${u.state === s ? "selected" : ""}>${s}</option>`)
              .join("")}
          </select>
        </div>
        <div class="field">
          <label>Category</label>
          <select id="pfCategory" class="select">
            <option value="">Select Category</option>
            ${CATEGORIES.map((c) => `<option value="${c}" ${u.category === c ? "selected" : ""}>${c}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label>Annual Family Income (₹ INR)</label>
          <input id="pfIncome" class="input" type="number" min="0" step="10000" value="${u.annual_income ?? ""}" placeholder="e.g. 180000" />
        </div>
        <div class="field">
          <label>Highest Education</label>
          <select id="pfEducation" class="select">
            <option value="">Select Qualification</option>
            ${QUALIFICATIONS.map((q) => `<option value="${q}" ${u.education === q ? "selected" : ""}>${q}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label>Gender</label>
          <select id="pfGender" class="select">
            <option value="">Select Gender</option>
            ${GENDERS.map((g) => `<option value="${g}" ${u.gender === g ? "selected" : ""}>${g}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label>Primary Occupation</label>
          <select id="pfOccupation" class="select">
            <option value="">Select Occupation</option>
            ${OCCUPATIONS.map((o) => `<option value="${o}" ${u.occupation === o ? "selected" : ""}>${o}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label>Agricultural Land (Acres, optional for Farmer schemes)</label>
          <input id="pfLand" class="input" type="number" min="0" step="0.1" value="${u.land_acres ?? 0}" />
        </div>
        <div class="field" style="display:flex; align-items:center; gap:8px; padding-top:22px;">
          <input id="pfMsme" type="checkbox" ${u.has_msme ? "checked" : ""} />
          <label for="pfMsme" style="margin:0; cursor:pointer;">Own or planning a Micro/Small Business (MSME)</label>
        </div>
      </div>

      <div>
        <strong style="font-size:14px;">${t("docLockerTitle")}</strong>
        <div class="doc-grid">
          ${ALL_DOCUMENTS.map(
            (doc) => `
            <label class="doc-check ${userDocs.has(doc) ? "checked" : ""}">
              <input type="checkbox" name="pfDocs" value="${escapeHtml(doc)}" ${userDocs.has(doc) ? "checked" : ""} onchange="this.parentElement.classList.toggle('checked', this.checked)" />
              <span>${escapeHtml(doc)}</span>
            </label>`
          ).join("")}
        </div>
      </div>

      <label style="display:flex; align-items:flex-start; gap:8px; font-size:12.5px; color:var(--text-muted);">
        <input id="pfConsent" type="checkbox" ${u.dpdp_consent ? "checked" : ""} required />
        <span>I consent to BharatDesk using my profile attributes solely for opportunity eligibility matching (India DPDP Act compliant).</span>
      </label>

      <div style="display:flex; justify-content:space-between; gap:10px; flex-wrap:wrap; align-items:center;">
        <button type="submit" class="btn btn-primary">${t("saveProfileBtn")}</button>
        <button type="button" class="btn btn-outline btn-sm" style="color:var(--danger); border-color:#FECACA;" onclick="deleteMyAccount()">Delete My Account & Data</button>
      </div>
    </form>`;
}

async function deleteMyAccount() {
  if (!confirm("Permanently delete your BharatDesk profile, saved items, and personal data?")) return;
  try {
    await api("/api/profile", { method: "DELETE" });
    state.token = "";
    state.user = null;
    localStorage.removeItem("bd_token");
    renderAuthHeader();
    showToast("Your account and personal data have been permanently deleted.");
    switchTab("home");
  } catch (err) {
    showToast(err.message);
  }
}

async function saveProfile(e) {
  e.preventDefault();
  const docs = Array.from(document.querySelectorAll('input[name="pfDocs"]:checked')).map((el) => el.value);
  const payload = {
    name: document.getElementById("pfName").value.trim(),
    age: document.getElementById("pfAge").value ? Number(document.getElementById("pfAge").value) : null,
    state: document.getElementById("pfState").value || null,
    category: document.getElementById("pfCategory").value || null,
    annual_income: document.getElementById("pfIncome").value !== "" ? Number(document.getElementById("pfIncome").value) : null,
    education: document.getElementById("pfEducation").value || null,
    gender: document.getElementById("pfGender").value || null,
    occupation: document.getElementById("pfOccupation").value || null,
    land_acres: document.getElementById("pfLand").value ? Number(document.getElementById("pfLand").value) : 0,
    has_msme: document.getElementById("pfMsme").checked,
    dpdp_consent: document.getElementById("pfConsent").checked,
    documents: docs,
  };

  try {
    state.user = await api("/api/profile", { method: "PUT", body: JSON.stringify(payload) });
    renderAuthHeader();
    showToast("Profile saved! Updating your personalized matches...");
    switchTab("matches");
  } catch (err) {
    showToast(err.message);
  }
}

async function openDetailModal(oppId) {
  try {
    const opp = await api(`/api/opportunities/${oppId}?lang=${state.lang}`);
    const title = state.lang === "hi" && opp.title_hi ? opp.title_hi : opp.title;
    const summary = state.lang === "hi" && opp.summary_hi ? opp.summary_hi : opp.summary;
    const el = opp.eligibility;
    const userDocs = new Set((state.user && state.user.documents) || []);

    document.getElementById("detailModalBody").innerHTML = `
      <div class="modal-header">
        <div>
          <div class="badge-row" style="margin-bottom:8px;">
            <span class="badge ${opp.stage === "stage_1" ? "badge-blue" : "badge-orange"}">${opp.stage === "stage_1" ? t("stage1Badge") : t("stage2Badge")}</span>
            <span class="badge badge-green">✔ ${t("verifiedBadge")}</span>
            ${deadlineBadge(opp)}
          </div>
          <h3>${escapeHtml(title)}</h3>
          <div class="card-org">${escapeHtml(opp.organization)}</div>
        </div>
        <button class="close-btn" onclick="closeModal('detailModal')">✕</button>
      </div>

      <div style="display:grid; gap:14px;">
        <p>${escapeHtml(summary)}</p>
        ${opp.benefits ? `<div class="panel" style="padding:12px; margin:0; background:var(--primary-soft);"><strong>Benefits:</strong> ${escapeHtml(opp.benefits)}</div>` : ""}

        <div>
          <strong>Live Eligibility Breakdown</strong>
          <div style="margin-top:6px;">${eligibilityBadge(el)}</div>
          ${el.reasons.length ? `<div class="reasons-box" style="margin-top:8px;"><strong>${t("whyYouQualify")}:</strong><ul>${el.reasons.map((r) => `<li>${escapeHtml(r)}</li>`).join("")}</ul></div>` : ""}
          ${el.failed_reasons.length ? `<div class="reasons-box gap" style="margin-top:8px;"><strong>${t("whyNotEligible")}:</strong><ul>${el.failed_reasons.map((r) => `<li>${escapeHtml(r)}</li>`).join("")}</ul></div>` : ""}
          ${el.status === "profile_needed" ? `<p style="font-size:13px; color:var(--text-muted); margin-top:6px;">Summary rule: ${escapeHtml(opp.eligibility_summary)}. Login & fill profile for automated checking.</p>` : ""}
        </div>

        <div>
          <strong>${t("docsChecklist")}</strong>
          <div class="docs-strip" style="margin-top:6px;">
            ${(opp.required_documents || []).map((doc) => {
              const hasIt = state.user && userDocs.has(doc);
              return `<span class="badge ${hasIt ? "badge-green" : "badge-amber"}">${hasIt ? "✔" : "○"} ${escapeHtml(doc)}</span>`;
            }).join("")}
          </div>
        </div>

        ${(opp.how_to_apply || []).length ? `
          <div>
            <strong>${t("howToApply")}</strong>
            <ol style="margin-left:18px; margin-top:6px; font-size:13.5px; color:#334155;">
              ${opp.how_to_apply.map((s) => `<li style="margin-bottom:4px;">${escapeHtml(s)}</li>`).join("")}
            </ol>
          </div>` : ""}

        <div style="display:flex; gap:10px; flex-wrap:wrap; padding-top:8px; border-top:1px solid var(--border);">
          <a class="btn btn-primary" href="${escapeHtml(opp.official_url)}" target="_blank" rel="noopener noreferrer">${t("officialPortal")} ↗</a>
          <button class="btn ${opp.is_saved ? "btn-accent" : "btn-outline"}" onclick="toggleSave(${opp.id}, ${opp.is_saved}); closeModal('detailModal')">
            ${opp.is_saved ? t("savedBtn") : t("saveBtn")}
          </button>
        </div>
      </div>`;
    openModal("detailModal");
  } catch (err) {
    showToast(err.message);
  }
}

// --- ADMIN PANEL ---
async function loadAdminPanel() {
  const container = document.getElementById("adminContent");
  const addBtn = document.getElementById("adminAddBtn");
  if (!state.user || !state.user.is_admin) {
    addBtn.classList.add("hidden");
    const demoBtn = state.authConfig.demo_otp_mode
      ? `<button class="btn btn-accent" onclick="demoLogin('admin')">Switch to Demo Admin</button>`
      : `<button class="btn btn-primary" onclick="openModal('otpModal')">${t("loginBtn")}</button>`;
    container.innerHTML = `
      <div style="text-align:center; padding:24px;">
        <p style="margin-bottom:14px;">Admin privileges are required to add, edit, or verify opportunities.${state.authConfig.demo_otp_mode ? "" : " Sign in with an admin phone number configured in ADMIN_PHONES."}</p>
        ${demoBtn}
      </div>`;
    return;
  }
  addBtn.classList.remove("hidden");

  try {
    const data = await api(`/api/opportunities?include_inactive=true&lang=${state.lang}`);
    container.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Title</th>
              <th>Module</th>
              <th>Stage</th>
              <th>Deadline</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            ${data.items.map((o) => `
              <tr>
                <td><strong>${escapeHtml(o.title)}</strong><br><small style="color:var(--text-muted);">${escapeHtml(o.organization)}</small></td>
                <td>${escapeHtml(moduleLabel(o.module))}</td>
                <td><span class="badge ${o.stage === "stage_1" ? "badge-blue" : "badge-orange"}">${o.stage}</span></td>
                <td>${escapeHtml(o.deadline)}</td>
                <td>
                  <div style="display:flex; gap:6px;">
                    <button class="btn btn-outline btn-sm" onclick="openAdminFormModal(${o.id})">Edit</button>
                    <button class="btn btn-outline btn-sm" style="color:var(--danger);" onclick="deleteOpportunity(${o.id})">Delete</button>
                  </div>
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>`;
  } catch (err) {
    showToast(err.message);
  }
}

async function openAdminFormModal(oppId = null) {
  let opp = null;
  if (oppId) {
    opp = await api(`/api/opportunities/${oppId}`);
  }
  const r = (opp && opp.rules) || {};
  document.getElementById("adminFormBody").innerHTML = `
    <div class="modal-header">
      <h3>${opp ? "Edit Opportunity" : "Add New Opportunity"}</h3>
      <button class="close-btn" onclick="closeModal('adminFormModal')">✕</button>
    </div>
    <form onsubmit="submitAdminForm(event, ${opp ? opp.id : "null"})" style="display:grid; gap:12px;">
      <div class="form-grid">
        <div class="field"><label>Title (English)*</label><input id="admTitle" class="input" required value="${escapeHtml(opp?.title || "")}" /></div>
        <div class="field"><label>Title (Hindi)</label><input id="admTitleHi" class="input" value="${escapeHtml(opp?.title_hi || "")}" /></div>
        <div class="field"><label>Organization*</label><input id="admOrg" class="input" required value="${escapeHtml(opp?.organization || "")}" /></div>
        <div class="field">
          <label>Module*</label>
          <select id="admModule" class="select">
            <option value="govt_jobs" ${opp?.module === "govt_jobs" ? "selected" : ""}>Govt Jobs (Stage 1)</option>
            <option value="scholarships" ${opp?.module === "scholarships" ? "selected" : ""}>Scholarships (Stage 1)</option>
            <option value="loans_msme" ${opp?.module === "loans_msme" ? "selected" : ""}>Loans / MSME (Stage 2)</option>
            <option value="schemes" ${opp?.module === "schemes" ? "selected" : ""}>Farmer & Govt Schemes (Stage 2)</option>
            <option value="women" ${opp?.module === "women" ? "selected" : ""}>Women Schemes (Stage 2)</option>
          </select>
        </div>
        <div class="field">
          <label>Launch Stage</label>
          <select id="admStage" class="select">
            <option value="stage_1" ${opp?.stage === "stage_1" ? "selected" : ""}>Stage 1 (MVP)</option>
            <option value="stage_2" ${opp?.stage === "stage_2" ? "selected" : ""}>Stage 2</option>
          </select>
        </div>
        <div class="field"><label>Deadline (YYYY-MM-DD or Rolling)*</label><input id="admDeadline" class="input" required value="${escapeHtml(opp?.deadline || "2026-12-31")}" /></div>
      </div>

      <div class="field"><label>Official Portal URL*</label><input id="admUrl" class="input" required value="${escapeHtml(opp?.official_url || "https://")}" /></div>
      <div class="field"><label>Summary (English)*</label><textarea id="admSummary" class="textarea" rows="2" required>${escapeHtml(opp?.summary || "")}</textarea></div>
      <div class="field"><label>Benefits</label><input id="admBenefits" class="input" value="${escapeHtml(opp?.benefits || "")}" /></div>

      <strong style="font-size:13px; margin-top:4px;">Structured Eligibility Rules</strong>
      <div class="form-grid">
        <div class="field"><label>Min Age</label><input id="admMinAge" class="input" type="number" value="${r.min_age ?? ""}" /></div>
        <div class="field"><label>Max Age</label><input id="admMaxAge" class="input" type="number" value="${r.max_age ?? ""}" /></div>
        <div class="field"><label>Max Annual Income (₹)</label><input id="admMaxIncome" class="input" type="number" value="${r.max_income ?? ""}" /></div>
        <div class="field">
          <label>Minimum Education</label>
          <select id="admMinEdu" class="select">
            <option value="">Any</option>
            ${QUALIFICATIONS.map((q) => `<option value="${q}" ${r.min_education === q ? "selected" : ""}>${q}</option>`).join("")}
          </select>
        </div>
        <div class="field"><label>Allowed Categories (comma-sep or All)</label><input id="admCats" class="input" value="${escapeHtml((r.allowed_categories || ["All"]).join(", "))}" /></div>
        <div class="field"><label>Allowed States (comma-sep or All)</label><input id="admStates" class="input" value="${escapeHtml((r.allowed_states || ["All"]).join(", "))}" /></div>
      </div>
      <div class="field"><label>Required Documents (comma-separated)</label><input id="admDocs" class="input" value="${escapeHtml((opp?.required_documents || ["Aadhaar Card"]).join(", "))}" /></div>

      <button type="submit" class="btn btn-primary">${opp ? "Update Opportunity" : "Create Opportunity"}</button>
    </form>`;
  openModal("adminFormModal");
}

async function submitAdminForm(e, oppId) {
  e.preventDefault();
  const splitCsv = (val) => val.split(",").map((s) => s.trim()).filter(Boolean);
  const cats = splitCsv(document.getElementById("admCats").value);
  const states = splitCsv(document.getElementById("admStates").value);
  const payload = {
    title: document.getElementById("admTitle").value.trim(),
    title_hi: document.getElementById("admTitleHi").value.trim(),
    organization: document.getElementById("admOrg").value.trim(),
    module: document.getElementById("admModule").value,
    stage: document.getElementById("admStage").value,
    deadline: document.getElementById("admDeadline").value.trim(),
    official_url: document.getElementById("admUrl").value.trim(),
    summary: document.getElementById("admSummary").value.trim(),
    benefits: document.getElementById("admBenefits").value.trim(),
    required_documents: splitCsv(document.getElementById("admDocs").value),
    rules: {
      min_age: document.getElementById("admMinAge").value ? Number(document.getElementById("admMinAge").value) : null,
      max_age: document.getElementById("admMaxAge").value ? Number(document.getElementById("admMaxAge").value) : null,
      max_income: document.getElementById("admMaxIncome").value ? Number(document.getElementById("admMaxIncome").value) : null,
      min_education: document.getElementById("admMinEdu").value || null,
      allowed_categories: cats.length ? cats : ["All"],
      allowed_states: states.length ? states : ["All"],
    },
  };

  try {
    if (oppId) {
      await api(`/api/admin/opportunities/${oppId}`, { method: "PUT", body: JSON.stringify(payload) });
      showToast("Opportunity updated!");
    } else {
      await api("/api/admin/opportunities", { method: "POST", body: JSON.stringify(payload) });
      showToast("New opportunity published!");
    }
    closeModal("adminFormModal");
    loadAdminPanel();
  } catch (err) {
    showToast(err.message);
  }
}

async function deleteOpportunity(id) {
  if (!confirm("Delete this opportunity permanently?")) return;
  try {
    await api(`/api/admin/opportunities/${id}`, { method: "DELETE" });
    showToast("Opportunity deleted");
    loadAdminPanel();
  } catch (err) {
    showToast(err.message);
  }
}

// --- OTP AUTH FLOW (REAL FIREBASE / TWILIO / MSG91 + DEMO) ---
function normalizeIndianPhoneForClient(raw) {
  let digits = (raw || "").replace(/\D/g, "");
  if (digits.length === 12 && digits.startsWith("91")) digits = digits.slice(2);
  if (digits.length !== 10) return null;
  return `+91${digits}`;
}

function loadScript(src) {
  return new Promise((resolve, reject) => {
    if (document.querySelector(`script[src="${src}"]`)) return resolve();
    const s = document.createElement("script");
    s.src = src;
    s.onload = resolve;
    s.onerror = () => reject(new Error(`Failed to load ${src}`));
    document.head.appendChild(s);
  });
}

async function ensureFirebaseAuth() {
  if (!state.authConfig.firebase_config) throw new Error("Firebase config missing.");
  await loadScript("https://www.gstatic.com/firebasejs/10.14.1/firebase-app-compat.js");
  await loadScript("https://www.gstatic.com/firebasejs/10.14.1/firebase-auth-compat.js");
  if (!window.firebase.apps.length) {
    window.firebase.initializeApp(state.authConfig.firebase_config);
  }
  if (!state.recaptchaVerifier) {
    state.recaptchaVerifier = new window.firebase.auth.RecaptchaVerifier("recaptcha-container", {
      size: "invisible",
    });
  }
  return window.firebase.auth();
}

function applyAuthModeVisibility() {
  const showDemo = Boolean(state.authConfig && state.authConfig.demo_otp_mode);
  const heroStudent = document.getElementById("heroDemoStudentBtn");
  const heroAdmin = document.getElementById("heroDemoAdminBtn");
  const modalDemoRow = document.getElementById("demoLoginRow");
  if (heroStudent) heroStudent.classList.toggle("hidden", !showDemo);
  if (heroAdmin) heroAdmin.classList.toggle("hidden", !showDemo);
  if (modalDemoRow) modalDemoRow.classList.toggle("hidden", !showDemo);
  const otpLbl = document.getElementById("otpCodeLabel");
  if (otpLbl) {
    otpLbl.textContent = state.authConfig.auth_provider === "demo" ? "Enter 4-digit OTP" : "Enter 6-digit SMS OTP";
  }
}

async function requestOtp() {
  const rawPhone = document.getElementById("otpPhoneInput").value.trim();
  const normalized = normalizeIndianPhoneForClient(rawPhone);
  if (!normalized) {
    showToast("Please enter a valid 10-digit Indian mobile number.");
    return;
  }

  const sendBtn = document.getElementById("sendOtpBtn");
  sendBtn.disabled = true;
  try {
    if (state.authConfig.auth_provider === "firebase") {
      const fbAuth = await ensureFirebaseAuth();
      state.firebaseConfirmation = await fbAuth.signInWithPhoneNumber(normalized, state.recaptchaVerifier);
      document.getElementById("otpVerifyBox").classList.remove("hidden");
      document.getElementById("demoOtpHint").textContent = `SMS OTP sent to ${normalized}`;
      document.getElementById("otpCodeInput").value = "";
      showToast(`SMS OTP sent to ${normalized}`);
      return;
    }

    const res = await api("/api/auth/request-otp", { method: "POST", body: JSON.stringify({ phone: normalized }) });
    document.getElementById("otpVerifyBox").classList.remove("hidden");
    const hint = document.getElementById("demoOtpHint");
    if (res.demo_otp) {
      hint.textContent = `Demo OTP: ${res.demo_otp}`;
      document.getElementById("otpCodeInput").value = res.demo_otp;
    } else {
      hint.textContent = `SMS OTP sent to ${res.phone}`;
      document.getElementById("otpCodeInput").value = "";
    }
  } catch (err) {
    showToast(err.message);
  } finally {
    sendBtn.disabled = false;
  }
}

function finishLoginSession(res) {
  state.token = res.access_token;
  state.user = res.user;
  localStorage.setItem("bd_token", state.token);
  closeModal("otpModal");
  renderAuthHeader();
  const needsProfile = res.is_new_user || (res.user && res.user.profile_completion < 100);
  showToast(res.is_new_user ? "Phone verified! Complete & save your profile to see matches." : `Welcome back ${state.user.name || state.user.phone}!`);
  if (needsProfile) switchTab("profile");
  else refreshCurrentTab();
}

async function verifyOtp() {
  const rawPhone = document.getElementById("otpPhoneInput").value.trim();
  const normalized = normalizeIndianPhoneForClient(rawPhone);
  const otp = document.getElementById("otpCodeInput").value.trim();
  if (!otp) {
    showToast("Please enter the OTP code.");
    return;
  }

  const verifyBtn = document.getElementById("verifyOtpBtn");
  verifyBtn.disabled = true;
  try {
    if (state.authConfig.auth_provider === "firebase") {
      if (!state.firebaseConfirmation) {
        throw new Error("Please request an SMS OTP first.");
      }
      const cred = await state.firebaseConfirmation.confirm(otp);
      const idToken = await cred.user.getIdToken();
      const res = await api("/api/auth/firebase-login", {
        method: "POST",
        body: JSON.stringify({ id_token: idToken }),
      });
      finishLoginSession(res);
      return;
    }

    const res = await api("/api/auth/verify-otp", {
      method: "POST",
      body: JSON.stringify({ phone: normalized || rawPhone, otp }),
    });
    finishLoginSession(res);
  } catch (err) {
    showToast(err.message);
  } finally {
    verifyBtn.disabled = false;
  }
}

async function demoLogin(role) {
  try {
    const res = await api(`/api/auth/demo-login?role=${role}`, { method: "POST" });
    state.token = res.access_token;
    state.user = res.user;
    localStorage.setItem("bd_token", state.token);
    closeModal("otpModal");
    renderAuthHeader();
    showToast(role === "admin" ? "Signed in as BharatDesk Admin" : "Signed in as Aarav (UP, OBC, Student)");
    if (role === "admin") switchTab("admin");
    else refreshCurrentTab();
  } catch (err) {
    showToast(err.message);
  }
}

function openModal(id) {
  document.getElementById(id).classList.add("open");
}

function closeModal(id) {
  document.getElementById(id).classList.remove("open");
}

document.querySelectorAll(".modal-backdrop").forEach((el) => {
  el.addEventListener("click", (e) => {
    if (e.target === el) el.classList.remove("open");
  });
});

async function init() {
  document.querySelectorAll(".lang-switch button").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.lang === state.lang);
  });
  try {
    state.authConfig = await api("/api/auth/config");
  } catch {
    state.authConfig = { auth_provider: "demo", demo_otp_mode: true, firebase_config: null };
  }
  if (state.token) {
    try {
      state.user = await api("/api/profile");
    } catch {
      state.token = "";
      localStorage.removeItem("bd_token");
    }
  }
  applyTranslations();
  applyAuthModeVisibility();
  loadOpportunities();
}

init();
