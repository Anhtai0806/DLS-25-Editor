package com.firsttouchgames.dls7;

import org.json.JSONObject;
import org.json.JSONArray;
import dalvik.system.DexClassLoader;
import java.lang.reflect.Method;

public class RosterSync25Test {
    private static void check(boolean condition) {
        if (!condition) throw new AssertionError();
    }

    public static void main(String[] args) throws Exception {
        JSONObject state = new JSONObject("{editor_roster_sync25:true}");
        JSONObject request = new JSONObject("{PMd:{Prf:{DrT:{Man:{LU:[8,7],Ro:[8]},Pl:[{ShN:99}],Name:'Keep'},Cur:{Cr:999}},Sys:{PeN:true}},SyncedMod:[{type:'Keep'}]}");
        RosterSync25.filter(state, request);
        JSONObject dream = request.getJSONObject("PMd").getJSONObject("Prf").getJSONObject("DrT");
        check(!dream.has("Man") && !dream.has("Pl") && dream.getString("Name").equals("Keep"));
        check(request.getJSONObject("PMd").getJSONObject("Prf").getJSONObject("Cur").getInt("Cr") == 999);
        check(request.getJSONArray("SyncedMod").length() == 1 && state.has("editor_roster_sync25"));
        RosterSync25.acknowledge(state, "FLUSHMODS", new JSONObject("{TR:'SUCCESS'}"));
        check(state.has("editor_roster_sync25"));
        RosterSync25.acknowledge(state, "SIGNIN", new JSONObject("{TR:'FAILED'}"));
        check(state.has("editor_roster_sync25"));
        RosterSync25.acknowledge(state, "SIGNIN", new JSONObject("{TR:'SUCCESS'}"));
        check(!state.has("editor_roster_sync25"));
        JSONObject fresh = new JSONObject("{PMd:{Prf:{DrT:{Man:{LU:[7,8],Ro:[7]},Pl:[{ShN:10}]}}}}");
        String before = fresh.toString();
        RosterSync25.filter(state, fresh);
        check(before.equals(fresh.toString()));
        JSONObject manager = new JSONObject("{LU:[1,2],Ro:[1],Frm:3,Phi:100,GKS:0}");
        RosterSync25.rejectManager(manager);
        check(manager.length() == 0);
        if (args.length == 1) checkMergeHook(args[0]);
        System.out.println("Roster sync: stale edits blocked, unrelated data preserved, normal edits restored after SIGNIN, rejected lineup and roles stay atomic");
    }

    private static void checkMergeHook(String dex) throws Exception {
        DexClassLoader loader = new DexClassLoader(dex, "/data/local/tmp", null, ClassLoader.getSystemClassLoader());
        Class<?> game = Class.forName("com.firsttouchgames.dls7.OfflineGame26", true, loader);
        Method merge = game.getDeclaredMethod("mergeClientChanges", JSONObject.class, JSONObject.class);
        merge.setAccessible(true);
        JSONArray roster = new JSONArray(), cards = new JSONArray(), bad = new JSONArray();
        for (int pid = 1; pid <= 20; pid++) {
            roster.put(pid);
            cards.put(new JSONObject().put("PID", pid).put("PPt", new JSONArray().put(1)));
            if (pid <= 18) bad.put(pid);
        }
        JSONObject manager = new JSONObject().put("LU", roster).put("Ro", new JSONArray("[2,3,4,5,6]"))
                .put("Frm", 3).put("Phi", 100).put("GKS", 0);
        JSONObject state = new JSONObject().put("Prf", new JSONObject().put("DrT", new JSONObject().put("Man", manager))
                .put("PrPs", new JSONObject().put("PrPl", cards)));
        String before = manager.toString();
        JSONObject changes = new JSONObject("{Prf:{DrT:{Man:{Ro:[3,3,3,3,3],Frm:2,Phi:0,GKS:1}}}}");
        changes.getJSONObject("Prf").getJSONObject("DrT").getJSONObject("Man").put("LU", bad);
        merge.invoke(null, state, changes);
        check(before.equals(manager.toString()));
        JSONArray valid = new JSONArray(roster.toString());
        valid.put(1, 3).put(2, 2);
        changes = new JSONObject("{Prf:{DrT:{Man:{Ro:[3,3,4,5,6]}}}}");
        changes.getJSONObject("Prf").getJSONObject("DrT").getJSONObject("Man").put("LU", valid);
        merge.invoke(null, state, changes);
        check(manager.getJSONArray("LU").getInt(1) == 3 && manager.getJSONArray("Ro").getInt(0) == 3);
        System.out.println("Actual patched OfflineGame26 merge hook: invalid lineup keeps all manager fields; valid lineup and role edits accepted");
    }
}
