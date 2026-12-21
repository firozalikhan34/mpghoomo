import {installLanguage} from "../i18n.mjs";
import {LIVE_MODE} from "../live-mode.mjs";
if(LIVE_MODE)import("./live-admin.mjs");else import("./admin.mjs");

installLanguage(document.querySelector("#admin-app"));
