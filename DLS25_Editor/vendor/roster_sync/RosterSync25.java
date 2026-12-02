package com.firsttouchgames.dls7;

import org.json.JSONObject;

/** Discard index-based edits queued before an Editor roster change. */
public final class RosterSync25 {
    private static final String PENDING = "editor_roster_sync25";

    public static void filter(JSONObject state, JSONObject request) throws Exception {
        if (!state.optBoolean(PENDING)) return;
        JSONObject changes = request.optJSONObject("PMd");
        JSONObject profile = changes == null ? null : changes.optJSONObject("Prf");
        JSONObject dream = profile == null ? null : profile.optJSONObject("DrT");
        if (dream == null) return;
        dream.remove("Man");
        // Cosmetic edits also index the old player array, so their PID is ambiguous.
        dream.remove("Pl");
    }

    public static void acknowledge(JSONObject state, String operation, JSONObject response) throws Exception {
        if (operation.equals("SIGNIN") && response.optString("TR").equals("SUCCESS"))
            state.remove(PENDING);
    }

    public static void rejectManager(JSONObject manager) {
        for (String key : new String[]{"LU", "Ro", "Frm", "Phi", "GKS"})
            manager.remove(key);
    }
}
