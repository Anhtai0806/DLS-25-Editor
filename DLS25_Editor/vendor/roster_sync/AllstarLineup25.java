package com.firsttouchgames.dls7;

import java.util.HashSet;
import java.util.Iterator;
import org.json.JSONArray;
import org.json.JSONObject;

/** The division Allstar match reads AsL, not team 504's ordinary squad. */
public final class AllstarLineup25 {
    // Native formation 0 (4-4-2), followed by seven substitutes.
    private static final int[] POSITIONS = {0,1,2,3,3,11,11,16,17,19,19,0,3,1,2,11,19,19};

    public static void refresh(JSONObject state, JSONObject catalog) throws Exception {
        JSONObject profile = state.getJSONObject("Prf");
        JSONObject fixture = profile.getJSONObject("Car").getJSONObject("Mai").optJSONObject("NFx");
        if (fixture == null || (fixture.optInt("HID", -1) != 504 && fixture.optInt("AID", -1) != 504)) return;

        JSONObject season = state.getJSONObject("local_seasons");
        JSONArray division = season.getJSONArray("tree").getJSONArray(season.getInt("division"));
        HashSet<Integer> clubs = new HashSet<>(), excluded = new HashSet<>();
        for (int i = 0; i < division.length(); i++)
            if (division.getInt(i) != 258) clubs.add(division.getInt(i));
        JSONArray owned = profile.getJSONObject("DrT").getJSONObject("Man").getJSONArray("LU");
        for (int i = 0; i < owned.length(); i++) excluded.add(owned.getInt(i));
        JSONArray cards = profile.getJSONObject("PrPs").getJSONArray("PrPl");
        for (int i = 0; i < cards.length(); i++) {
            JSONObject card = cards.getJSONObject(i);
            JSONArray pools = card.optJSONArray("PPt");
            if (pools != null) for (int j = 0; j < pools.length(); j++)
                if (pools.getInt(j) == 1) excluded.add(card.getInt("PID"));
        }

        JSONObject players = catalog.getJSONObject("players");
        HashSet<Integer> candidates = new HashSet<>();
        Iterator<String> keys = players.keys();
        while (keys.hasNext()) {
            int pid = Integer.parseInt(keys.next());
            JSONObject player = players.getJSONObject(Integer.toString(pid));
            if (pid <= 0 || pid >= 65535 || excluded.contains(pid) || player.optBoolean("hidden")
                    || player.optBoolean("retired") || !player.optBoolean("available", true)
                    || player.optInt("special_type") != 0) continue;
            JSONArray teams = player.optJSONArray("native_teams");
            if (teams != null) for (int i = 0; i < teams.length(); i++)
                if (clubs.contains(teams.getInt(i))) { candidates.add(pid); break; }
        }

        JSONArray lineup = new JSONArray();
        for (int position : POSITIONS) {
            int best = -1, bestFit = -1, bestRating = -1;
            int group = position == 0 ? 0 : position <= 5 ? 1 : position == 19 ? 3 : 2;
            for (int pid : candidates) {
                JSONObject player = players.getJSONObject(Integer.toString(pid));
                if (player.getInt("position_group") != group) continue;
                int natural = player.getInt("position");
                int fit = natural == position || (position == 3 && natural == 5) ? 1 : 0;
                int rating = player.getJSONObject("profile").getInt("IRa");
                if (fit > bestFit || (fit == bestFit && (rating > bestRating
                        || (rating == bestRating && pid < best)))) {
                    best = pid; bestFit = fit; bestRating = rating;
                }
            }
            if (best == -1) throw new IllegalArgumentException("Not enough division players for Allstar lineup");
            lineup.put(best);
            candidates.remove(best);
        }
        // Publish only a complete, unique squad; never leave a partially filled AsL.
        profile.put("AsL", new JSONObject().put("PID", lineup).put("Frm", 0));
    }
}
