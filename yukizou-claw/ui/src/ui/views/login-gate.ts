import { html } from "lit";
import { t } from "../../i18n/index.ts";
import type { AppViewState } from "../app-view-state.ts";
import { icons } from "../icons.ts";
import { normalizeBasePath } from "../navigation.ts";
import { agentLogoUrl } from "./agents-utils.ts";

export function renderLoginGate(state: AppViewState) {
  return html`
    <div class="login-gate" style="display: flex; align-items: center; justify-content: center; height: 100vh;">
      <div style="font-size: 1.2rem; color: var(--color-text-muted);">Connecting to Gateway...</div>
    </div>
  `;
}
