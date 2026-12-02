import android.content.Context;
import android.content.ContextWrapper;
import android.content.res.AssetManager;
import dalvik.system.DexClassLoader;
import java.io.File;
import java.io.InputStream;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.zip.ZipFile;
import org.json.JSONArray;
import org.json.JSONObject;

/** Exercise the exported APK's actual startup and photo installer in isolated files. */
public final class ExportProfileCheck {
    private static ClassLoader loader;
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
    private static byte[] entry(ZipFile zip, String name) throws Exception {
        try (InputStream input = zip.getInputStream(zip.getEntry(name))) { return input.readAllBytes(); }
    }
    private static JSONObject asset(ZipFile zip, String name) throws Exception {
        return new JSONObject(new String(entry(zip, "assets/droicer/offline26/" + name), StandardCharsets.UTF_8));
    }
    private static Object call(String type, String method, Class<?>[] types, Object... args) throws Exception {
        Method target = loader.loadClass("com.firsttouchgames.dls7." + type).getDeclaredMethod(method, types);
        target.setAccessible(true);
        return target.invoke(null, args);
    }
    private static Map<Integer, String> owned(JSONObject profile) throws Exception {
        Map<Integer, String> result = new HashMap<>();
        JSONArray cards = profile.getJSONObject("PrPs").getJSONArray("PrPl");
        for (int i = 0; i < cards.length(); i++) {
            JSONObject card = cards.getJSONObject(i);
            JSONArray pools = card.optJSONArray("PPt");
            if (pools != null) for (int j = 0; j < pools.length(); j++)
                if (pools.getInt(j) == 1) result.put(card.getInt("PID"), card.toString());
        }
        return result;
    }
    public static void main(String[] args) throws Exception {
        loader = new DexClassLoader(args[0], args[1], null, ClassLoader.getSystemClassLoader());
        try (ZipFile zip = new ZipFile(args[0])) {
            JSONObject seed = asset(zip, "profile-template26.json");
            check(!seed.optBoolean("fresh_profile") && !seed.has("PrD"), "Export must use the saved state");
            check(!seed.optBoolean("local_credentials") && !seed.getJSONObject("metadata").has("Tok"), "Source session leaked");
            JSONObject expected = new JSONObject(seed.toString());
            JSONObject config = asset(zip, "config26.json"), catalog = asset(zip, "catalog26.json");
            Class<?>[] pair = {JSONObject.class, JSONObject.class};
            if ((Boolean) call("LocalCatalog25", "needs", pair, seed, catalog))
                seed = (JSONObject) call("LocalCatalog25", "migrate", new Class<?>[]{JSONObject.class, JSONObject.class, JSONObject.class},
                    seed, catalog, asset(zip, "catalog25-migration.json"));
            call("LocalModes25", "configure", new Class<?>[]{JSONObject.class, long.class}, config, System.currentTimeMillis()/1000);
            seed = (JSONObject) call("TeamsCatalog25", "migrate", pair, seed, asset(zip, "team-catalog25.json"));
            seed = (JSONObject) call("StadiumGeometry25", "migrate", pair, seed, asset(zip, "stadium-geometry25.json"));
            Class<?> game = loader.loadClass("com.firsttouchgames.dls7.OfflineGame26");
            Constructor<?> constructor = game.getDeclaredConstructor(JSONObject.class, JSONObject.class, JSONObject.class);
            constructor.setAccessible(true);
            Object instance = constructor.newInstance(config, catalog, seed);
            Method snapshot = game.getDeclaredMethod("snapshot"); snapshot.setAccessible(true);
            JSONObject state = (JSONObject) snapshot.invoke(instance);
            JSONObject captain = (JSONObject) call("CustomDroicer25", "ensureCaptain", pair, state, catalog);
            if (captain != null) state = captain;
            call("LocalModes25", "initialize", pair, state, config);
            call("LocalCatalog25", "mark", pair, state, catalog);
            JSONObject profile = state.getJSONObject("Prf"), original = expected.getJSONObject("Prf");
            for (String key : new String[]{"DrT", "Cur", "Car", "DSPls"})
                check(profile.getJSONObject(key).toString().equals(original.getJSONObject(key).toString()), "Changed " + key);
            check(owned(profile).equals(owned(original)), "Owned cards or trained stats changed");
            check(state.getJSONObject("local_seasons").toString().equals(expected.getJSONObject("local_seasons").toString()), "Season changed");
            check(state.optInt("completed_matches") == expected.optInt("completed_matches"), "Match history changed");
            check(state.optBoolean("local_credentials") && state.getJSONObject("metadata").has("Tok"), "New session not generated");

            AssetManager assets = AssetManager.class.getDeclaredConstructor().newInstance();
            AssetManager.class.getMethod("addAssetPath", String.class).invoke(assets, args[0]);
            Context context = new ContextWrapper(null) {
                public AssetManager getAssets() { return assets; }
                public Context getApplicationContext() { return this; }
            };
            Class<?> provider = loader.loadClass("com.firsttouchgames.dls7.BundledAssetsProvider");
            Field contextField = provider.getDeclaredField("context"); contextField.setAccessible(true); contextField.set(null, context);
            Method install = provider.getDeclaredMethod("install", JSONObject.class, File.class); install.setAccessible(true);
            JSONObject bundle = new JSONObject(new String(entry(zip, "assets/droicer/bundle-index.json"), StandardCharsets.UTF_8));
            JSONArray data = bundle.getJSONArray("data");
            File directory = Files.createTempDirectory(new File(args[1]).toPath(), "dls25-export-check-").toFile();
            try {
                for (int i = 0; i < data.length(); i++) {
                    JSONObject item = data.getJSONObject(i);
                    check(item.getString("filename").matches("[0-9]+_[0-9]+\\.webp"), "Unexpected private file");
                    File target = new File(directory, item.getString("filename"));
                    install.invoke(null, item, target);
                    check(Arrays.equals(Files.readAllBytes(target.toPath()), entry(zip, "assets/" + item.getString("asset"))), "Photo mismatch");
                    check(target.delete(), "Photo cleanup failed");
                }
            } finally { directory.delete(); }
            System.out.println("PASS: exported APK startup preserves " + owned(profile).size() + " owned cards, trained stats, squad, currency, Career and season; new session generated; " + data.length() + " custom photos installed in isolated files");
        }
    }
}
