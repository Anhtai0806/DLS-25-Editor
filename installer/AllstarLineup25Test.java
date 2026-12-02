package com.firsttouchgames.dls7;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.HashSet;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import dalvik.system.DexClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;

public final class AllstarLineup25Test {
    private static void check(boolean condition) { if (!condition) throw new AssertionError(); }
    private static JSONObject read(String path) throws Exception {
        return new JSONObject(new String(Files.readAllBytes(Paths.get(path)), StandardCharsets.UTF_8));
    }
    private static void verify(JSONObject state, JSONObject catalog) throws Exception {
        JSONArray lineup = state.getJSONObject("Prf").getJSONObject("AsL").getJSONArray("PID");
        JSONArray division = state.getJSONObject("local_seasons").getJSONArray("tree")
                .getJSONArray(state.getJSONObject("local_seasons").getInt("division"));
        HashSet<Integer> clubs = new HashSet<>(), owned = new HashSet<>(), seen = new HashSet<>();
        for (int i = 0; i < division.length(); i++) if (division.getInt(i) != 258) clubs.add(division.getInt(i));
        JSONArray roster = state.getJSONObject("Prf").getJSONObject("DrT").getJSONObject("Man").getJSONArray("LU");
        for (int i = 0; i < roster.length(); i++) owned.add(roster.getInt(i));
        check(lineup.length() == 18);
        int[] groups = {0,1,1,1,1,2,2,2,2,3,3,0,1,1,1,2,3,3};
        for (int i = 0; i < lineup.length(); i++) {
            int pid = lineup.getInt(i);
            check(pid > 0 && !owned.contains(pid) && seen.add(pid));
            JSONObject player = catalog.getJSONObject("players").getJSONObject(Integer.toString(pid));
            check(player.getInt("position_group") == groups[i]);
            check(!player.optBoolean("hidden") && !player.optBoolean("retired"));
            JSONArray teams = player.getJSONArray("native_teams");
            boolean member = false;
            for (int j = 0; j < teams.length(); j++) member |= clubs.contains(teams.getInt(j));
            check(member);
        }
    }
    public static void main(String[] args) throws Exception {
        JSONObject original = read(args[0]), catalog = read(args[1]);
        for (int division = 0; division < 8; division++) {
            JSONObject state = new JSONObject(original.toString());
            state.getJSONObject("local_seasons").put("division", division);
            JSONObject profile = state.getJSONObject("Prf");
            profile.put("AsL", new JSONObject("{PID:[0,0,0],Frm:0}"));
            String before = state.toString();
            AllstarLineup25.refresh(state, catalog);
            verify(state, catalog);
            String once = profile.getJSONObject("AsL").toString();
            AllstarLineup25.refresh(state, catalog);
            check(once.equals(profile.getJSONObject("AsL").toString()));
            // Only AsL may change, including after a corrupted or empty squad.
            JSONObject expected = new JSONObject(before);
            expected.getJSONObject("Prf").put("AsL", profile.getJSONObject("AsL"));
            check(expected.toString().equals(state.toString()));
            int removed = profile.getJSONObject("AsL").getJSONArray("PID").getInt(1);
            profile.getJSONObject("DrT").getJSONObject("Man").getJSONArray("LU").put(removed);
            AllstarLineup25.refresh(state, catalog);
            verify(state, catalog);
            check(profile.getJSONObject("AsL").getJSONArray("PID").getInt(1) != removed);
        }
        JSONObject state = new JSONObject(original.toString());
        state.getJSONObject("Prf").getJSONObject("Car").getJSONObject("Mai").getJSONObject("NFx").put("AID", 22);
        String before = state.toString();
        AllstarLineup25.refresh(state, new JSONObject());
        check(before.equals(state.toString()));
        state = new JSONObject(original.toString());
        before = state.toString();
        boolean rejected = false;
        try { AllstarLineup25.refresh(state, new JSONObject("{players:{}}")); }
        catch (IllegalArgumentException expected) { rejected = true; }
        check(rejected && before.equals(state.toString()));
        if (args.length == 4) {
            DexClassLoader loader = new DexClassLoader(args[2], "/data/local/tmp", null, ClassLoader.getSystemClassLoader());
            Class<?> game = Class.forName("com.firsttouchgames.dls7.OfflineGame26", true, loader);
            Constructor<?> constructor = game.getDeclaredConstructor(JSONObject.class, JSONObject.class, JSONObject.class);
            constructor.setAccessible(true);
            Object instance = constructor.newInstance(read(args[3]), catalog, original);
            Method snapshot = game.getDeclaredMethod("snapshot");
            snapshot.setAccessible(true);
            verify((JSONObject) snapshot.invoke(instance), catalog);
            Field field = game.getDeclaredField("state");
            field.setAccessible(true);
            ((JSONObject) field.get(instance)).getJSONObject("Prf").put("AsL", new JSONObject("{PID:[0,0],Frm:0}"));
            Method prepare = game.getDeclaredMethod("prepare", String.class, JSONObject.class);
            prepare.setAccessible(true);
            Object prepared = prepare.invoke(instance, "SIGNIN", new JSONObject());
            Field preparedState = prepared.getClass().getDeclaredField("state");
            preparedState.setAccessible(true);
            JSONObject fixed = (JSONObject) preparedState.get(prepared);
            verify(fixed, catalog);
            Field response = prepared.getClass().getDeclaredField("response");
            response.setAccessible(true);
            JSONObject sent = (JSONObject) response.get(prepared);
            check(sent.getJSONObject("PrD").getJSONObject("Prf").getJSONObject("AsL").toString()
                    .equals(fixed.getJSONObject("Prf").getJSONObject("AsL").toString()));
            System.out.println("Actual patched game: constructor and SIGNIN both repair AsL; response matches saved state");
        }
        System.out.println("Allstar: eight divisions, 18 unique players, positions, bench GK, owned-player replacement, deterministic refresh, unrelated-state preservation and atomic failure passed");
    }
}
