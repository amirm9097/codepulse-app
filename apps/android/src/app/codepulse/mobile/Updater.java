package app.codepulse.mobile;

import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** Secure Android updater: manifest validation, SHA-256 check, package signature check and official installer flow. */
public class Updater {
    private static final int MAX_MANIFEST = 262144;
    private static final long MAX_PACKAGE = 250L * 1024L * 1024L;

    public interface Listener {
        void onUpdateChanged();
    }

    private final Context context;
    private final NativeStore store;
    private final Notifier notifier;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final String siteRoot;
    private final String currentVersion;
    private final String packageName;
    private final Listener listener;

    private boolean checked = false;
    private boolean available = false;
    private boolean mandatory = false;
    private boolean downloading = false;
    private boolean downloaded = false;
    private boolean verified = false;
    private String latest = null;
    private String notes = "";
    private String releaseDate = "";
    private String downloadUrl = null;
    private String sha256 = null;
    private long expectedSize = 0;
    private double progress = 0;
    private String error = null;
    private String downloadedPath = null;
    private boolean pendingUnknownSources = false;
    private boolean installRequested = false;

    public Updater(Context context, NativeStore store, Notifier notifier, String siteRoot, String currentVersion, Listener listener) {
        this.context = context;
        this.store = store;
        this.notifier = notifier;
        this.siteRoot = siteRoot;
        this.currentVersion = currentVersion;
        this.packageName = context.getPackageName();
        this.listener = listener;
    }

    // ---------- state for the bridge ----------

    public synchronized JSONObject toJson() {
        JSONObject out = new JSONObject();
        try {
            out.put("available", available);
            out.put("latest", available && latest != null ? latest : JSONObject.NULL);
            out.put("mandatory", mandatory);
            out.put("notes", notes == null ? "" : notes);
            out.put("releaseDate", releaseDate == null ? "" : releaseDate);
            out.put("downloading", downloading);
            out.put("progress", Math.round(progress * 10.0) / 10.0);
            out.put("downloaded", downloaded);
            out.put("verified", verified);
            out.put("error", error == null || error.isEmpty() ? JSONObject.NULL : error);
        } catch (Exception ignored) {
            // Ignore.
        }
        return out;
    }

    public synchronized boolean isChecked() { return checked; }
    public synchronized boolean isAvailable() { return available; }
    public synchronized boolean isDownloading() { return downloading; }
    public synchronized String lastCheck() { return store.getString("last_update_check", ""); }

    private void changed() {
        main.post(new Runnable() {
            @Override
            public void run() {
                if (listener != null) listener.onUpdateChanged();
            }
        });
    }

    // ---------- manifest check ----------

    public void check(final boolean manual, final Runnable done) {
        new Thread(new Runnable() {
            @Override
            public void run() {
                String failure = null;
                try {
                    String manifestUrl = siteRoot + "/downloads/update.json";
                    HttpURLConnection connection = (HttpURLConnection) new URL(manifestUrl).openConnection();
                    connection.setConnectTimeout(15000);
                    connection.setReadTimeout(20000);
                    connection.setRequestProperty("Cache-Control", "no-cache");
                    connection.setRequestProperty("Accept", "application/json");
                    int status = connection.getResponseCode();
                    if (status != 200) {
                        failure = "Could not download the update manifest (status " + status + ").";
                    } else {
                        byte[] body = readLimited(connection.getInputStream(), MAX_MANIFEST);
                        if (body == null) {
                            failure = "The update manifest is too large.";
                        } else {
                            failure = applyManifest(new String(body, "UTF-8"));
                        }
                    }
                    connection.disconnect();
                } catch (Exception e) {
                    failure = "Could not reach the update server. Check your internet connection.";
                }
                boolean manualCopy = manual;
                String failureCopy = failure;
                synchronized (Updater.this) {
                    checked = true;
                    store.setString("last_update_check", NativeStore.nowIso());
                    if (failureCopy != null) {
                        available = false;
                        mandatory = false;
                        downloading = false;
                        downloaded = false;
                        verified = false;
                        latest = null;
                        notes = "";
                        releaseDate = "";
                        progress = 0;
                        error = failureCopy;
                    }
                }
                if (failureCopy != null && manualCopy) {
                    notifier.notifyRoute("/settings?tab=application", 5001, "Update check failed", failureCopy, Notifier.CHANNEL_UPDATES);
                }
                changed();
                if (done != null) main.post(done);
            }
        }, "codepulse-update-check").start();
    }

    private String applyManifest(String text) {
        try {
            JSONObject root = new JSONObject(text);
            String latestVersion = root.optString("latest_version", root.optString("version", ""));
            if (!NativeStore.validVersion(latestVersion)) return "The update manifest has an invalid version.";
            String minSupported = root.optString("min_supported_version", "0.0.0");
            if (!NativeStore.validVersion(minSupported)) return "The update manifest has an invalid minimum version.";
            JSONArray packages = root.optJSONArray("packages");
            JSONObject match = null;
            if (packages != null) {
                for (int i = 0; i < packages.length(); i++) {
                    JSONObject pkg = packages.optJSONObject(i);
                    if (pkg == null) continue;
                    if ("android".equals(pkg.optString("platform", ""))) {
                        match = pkg;
                        break;
                    }
                }
            }
            boolean newer = NativeStore.compareVersions(latestVersion, currentVersion) > 0;
            boolean unsupported = NativeStore.compareVersions(currentVersion, minSupported) < 0;
            if (!newer) {
                if (unsupported) return "This version of CODEPULSE is no longer supported, and the manifest has no valid update for it.";
                synchronized (this) {
                    available = false;
                    mandatory = false;
                    latest = latestVersion;
                    notes = root.optString("release_notes", "");
                    releaseDate = root.optString("release_date", "");
                    error = null;
                }
                return null;
            }
            if (match == null) return "The update manifest has no Android package.";
            String url = match.optString("download_url", "");
            if (!isAllowedUrl(url)) return "The update manifest has an unsafe download URL.";
            long size = match.optLong("size", 0);
            if (size <= 0 || size > MAX_PACKAGE) return "The update manifest has an invalid file size.";
            String sha = match.optString("sha256", "");
            if (!sha.matches("^[0-9a-fA-F]{64}$")) return "The update manifest has an invalid SHA-256 checksum.";
            boolean isMandatory = root.optBoolean("mandatory", false) || match.optBoolean("mandatory", false) || unsupported;
            synchronized (this) {
                latest = latestVersion;
                notes = root.optString("release_notes", "");
                releaseDate = root.optString("release_date", "");
                downloadUrl = url;
                sha256 = sha.toLowerCase(Locale.US);
                expectedSize = size;
                mandatory = isMandatory;
                available = true;
                downloading = false;
                downloaded = false;
                verified = false;
                downloadedPath = null;
                progress = 0;
                error = null;
            }
            return null;
        } catch (Exception e) {
            return "The update manifest is not valid JSON.";
        }
    }

    private boolean isAllowedUrl(String url) {
        if (url == null || url.isEmpty()) return false;
        try {
            Uri base = Uri.parse(siteRoot);
            Uri target = Uri.parse(url);
            String scheme = target.getScheme();
            String host = target.getHost();
            if (scheme == null || host == null || base.getScheme() == null || base.getHost() == null) return false;
            if (!scheme.equalsIgnoreCase(base.getScheme()) || !host.equalsIgnoreCase(base.getHost())) return false;
            String path = target.getPath();
            return path != null && path.startsWith("/downloads/") && path.toLowerCase(Locale.US).endsWith(".apk");
        } catch (Exception e) {
            return false;
        }
    }

    // ---------- download and verify ----------

    public void downloadAndInstall(final Runnable done) {
        synchronized (this) {
            if (!available) {
                if (done != null) main.post(done);
                return;
            }
            if (downloaded && verified) {
                installRequested = true;
                main.post(new Runnable() {
                    @Override
                    public void run() {
                        installDownloaded();
                        if (done != null) done.run();
                    }
                });
                return;
            }
            if (downloading) {
                if (done != null) main.post(done);
                return;
            }
            downloading = true;
            downloaded = false;
            verified = false;
            progress = 0;
            error = null;
            installRequested = true;
        }
        changed();
        notifier.notifyUpdateProgress(0, "Starting download...");
        new Thread(new Runnable() {
            @Override
            public void run() {
                downloadWorker();
                changed();
                if (done != null) main.post(done);
            }
        }, "codepulse-update-download").start();
    }

    private void downloadWorker() {
        String url;
        String expectedSha;
        long expected;
        String version;
        synchronized (this) {
            url = downloadUrl;
            expectedSha = sha256;
            expected = expectedSize;
            version = latest;
        }
        File target = null;
        String failure = null;
        String path = null;
        HttpURLConnection connection = null;
        InputStream input = null;
        FileOutputStream output = null;
        try {
            File dir = ApkProvider.updatesDir(context);
            if (!dir.exists()) dir.mkdirs();
            String safeVersion = version == null ? "update" : version.replaceAll("[^0-9A-Za-z._-]", "");
            target = new File(dir, "CODEPULSE-" + safeVersion + ".apk");
            connection = (HttpURLConnection) new URL(url).openConnection();
            connection.setConnectTimeout(20000);
            connection.setReadTimeout(30000);
            connection.setRequestProperty("Cache-Control", "no-cache");
            int status = connection.getResponseCode();
            if (status != 200) {
                failure = "The download server answered with status " + status + ".";
            } else {
                input = connection.getInputStream();
                output = new FileOutputStream(target);
                MessageDigest digest = MessageDigest.getInstance("SHA-256");
                byte[] buffer = new byte[65536];
                long total = 0;
                int lastPercent = -1;
                int read;
                while ((read = input.read(buffer)) > 0) {
                    total += read;
                    if (total > expected) {
                        failure = "The download is larger than the manifest states.";
                        break;
                    }
                    output.write(buffer, 0, read);
                    digest.update(buffer, 0, read);
                    int percent = (int) Math.min(100, total * 100 / Math.max(1, expected));
                    if (percent != lastPercent) {
                        lastPercent = percent;
                        synchronized (this) {
                            progress = expected > 0 ? total * 100.0 / expected : 0;
                        }
                        notifier.notifyUpdateProgress(percent, "Downloading update... " + percent + "%");
                    }
                }
                if (failure == null) {
                    output.getFD().sync();
                    output.close();
                    output = null;
                    if (total != expected) {
                        failure = "The download is incomplete.";
                    } else {
                        String actual = hex(digest.digest());
                        if (!actual.equalsIgnoreCase(expectedSha)) {
                            failure = "The SHA-256 checksum does not match. The file was deleted and was not offered for install.";
                        } else {
                            String packageError = verifyPackage(target);
                            if (packageError != null) {
                                failure = packageError;
                            } else {
                                path = target.getAbsolutePath();
                            }
                        }
                    }
                }
            }
        } catch (Exception e) {
            failure = "The download was interrupted or the network failed. Your current CODEPULSE is unchanged.";
        } finally {
            if (output != null) {
                try { output.close(); } catch (Exception ignored) { }
            }
            if (input != null) {
                try { input.close(); } catch (Exception ignored) { }
            }
            if (connection != null) connection.disconnect();
        }
        notifier.cancelUpdateProgress();
        synchronized (this) {
            downloading = false;
            if (failure != null) {
                downloaded = false;
                verified = false;
                downloadedPath = null;
                error = failure;
                installRequested = false;
                if (target != null && target.exists()) target.delete();
            } else {
                downloaded = true;
                verified = true;
                downloadedPath = path;
                progress = 100;
                error = null;
            }
        }
        if (failure == null) {
            notifier.notifyRoute("/settings?tab=application", 5002, "CODEPULSE update ready",
                    "The update passed the checksum and package signature check. Android will ask you to confirm the install.",
                    Notifier.CHANNEL_UPDATES);
            boolean shouldInstall;
            synchronized (this) { shouldInstall = installRequested; }
            if (shouldInstall) {
                main.post(new Runnable() {
                    @Override
                    public void run() {
                        installDownloaded();
                    }
                });
            }
        } else {
            notifier.notifyRoute("/settings?tab=application", 5003, "CODEPULSE update failed", failure, Notifier.CHANNEL_UPDATES);
        }
    }

    /** Verifies package name, version and signing certificate compatibility. Returns an error text or null. */
    private String verifyPackage(File file) {
        try {
            PackageManager pm = context.getPackageManager();
            PackageInfo installed = pm.getPackageInfo(packageName, 0);
            PackageInfo archive = pm.getPackageArchiveInfo(file.getAbsolutePath(), PackageManager.GET_SIGNATURES);
            if (archive == null) return "The downloaded file is not a valid Android app package.";
            if (!packageName.equals(archive.packageName)) return "The update package belongs to a different app and was rejected.";
            if (archive.versionCode <= installed.versionCode) return "The update package is not newer than the installed app.";
            if (archive.versionName != null && latest != null && NativeStore.compareVersions(archive.versionName, latest) != 0) {
                return "The update package version does not match the update manifest and was rejected.";
            }
            List<String> currentCerts = certificateDigests(pm, installed, false, null);
            List<String> archiveCerts = certificateDigests(pm, archive, true, file.getAbsolutePath());
            if (currentCerts.isEmpty() || archiveCerts.isEmpty()) {
                return "Could not verify the signing certificate of the update package.";
            }
            for (String cert : archiveCerts) {
                if (!currentCerts.contains(cert)) {
                    return "The update package is signed with a different key. It cannot replace the installed CODEPULSE app and was rejected.";
                }
            }
            return null;
        } catch (Exception e) {
            return "Could not verify the update package: " + e.getMessage();
        }
    }

    private List<String> certificateDigests(PackageManager pm, PackageInfo info, boolean archive, String archivePath) {
        List<String> out = new ArrayList<>();
        Signature[] signatures = info.signatures;
        if ((signatures == null || signatures.length == 0) && Build.VERSION.SDK_INT >= 28) {
            try {
                int flag = 0x08000000; // GET_SIGNING_CERTIFICATES
                PackageInfo modern = archive && archivePath != null
                        ? pm.getPackageArchiveInfo(archivePath, flag)
                        : pm.getPackageInfo(packageName, flag);
                if (modern != null) {
                    Field field = PackageInfo.class.getField("signingInfo");
                    Object signingInfo = field.get(modern);
                    if (signingInfo != null) {
                        Method method = signingInfo.getClass().getMethod("getApkContentsSigners");
                        Object result = method.invoke(signingInfo);
                        if (result instanceof Signature[]) signatures = (Signature[]) result;
                    }
                }
            } catch (Exception ignored) {
                // Fall back to signatures above.
            }
        }
        if (signatures == null) return out;
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            for (Signature signature : signatures) {
                if (signature != null) out.add(hex(digest.digest(signature.toByteArray())));
            }
        } catch (Exception ignored) {
            // Return what was collected.
        }
        return out;
    }

    // ---------- installation ----------

    public void installDownloaded() {
        String path;
        synchronized (this) {
            if (!downloaded || !verified || downloadedPath == null) return;
            path = downloadedPath;
        }
        if (Build.VERSION.SDK_INT >= 26 && !canRequestPackageInstalls()) {
            pendingUnknownSources = true;
            try {
                Intent intent = new Intent("android.settings.MANAGE_UNKNOWN_APP_SOURCES");
                intent.setData(Uri.parse("package:" + packageName));
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                context.startActivity(intent);
                synchronized (this) {
                    error = "Allow CODEPULSE to install unknown apps, then return to finish the update.";
                }
                changed();
            } catch (Exception e) {
                synchronized (this) {
                    error = "Android does not allow this app to open the install permission screen. Open Android Settings > Apps > CODEPULSE > Install unknown apps and allow it, then try again.";
                }
                changed();
            }
            return;
        }
        launchInstaller(path);
    }

    /** Called when the activity resumes; finishes the install after the user grants the permission. */
    public void onResume() {
        boolean retry;
        synchronized (this) {
            retry = pendingUnknownSources && downloaded && verified && downloadedPath != null;
        }
        if (!retry) return;
        if (Build.VERSION.SDK_INT >= 26 && !canRequestPackageInstalls()) return;
        pendingUnknownSources = false;
        synchronized (this) {
            error = null;
        }
        changed();
        installDownloaded();
    }

    private void launchInstaller(String path) {
        try {
            File file = new File(path);
            if (!file.exists()) {
                synchronized (this) {
                    downloaded = false;
                    verified = false;
                    error = "The downloaded update file is missing. Download it again.";
                }
                changed();
                return;
            }
            // Android 7 and newer reject file:// URIs from another app's file
            // space, so the APK is shared through our read-only provider.
            Uri apkUri = ApkProvider.uriFor(context, file);
            Intent intent = new Intent(Intent.ACTION_VIEW);
            intent.setDataAndType(apkUri, "application/vnd.android.package-archive");
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            context.startActivity(intent);
        } catch (Exception e) {
            synchronized (this) {
                error = "Android could not open the package installer. Your current CODEPULSE is unchanged. Open the update again from Application settings, or download the APK from the CODEPULSE website.";
            }
            changed();
            notifier.notifyRoute("/settings?tab=application", 5004, "Update could not start", error, Notifier.CHANNEL_UPDATES);
        }
    }

    private boolean canRequestPackageInstalls() {
        try {
            PackageManager pm = context.getPackageManager();
            Method method = pm.getClass().getMethod("canRequestPackageInstalls");
            Object result = method.invoke(pm);
            return result instanceof Boolean && (Boolean) result;
        } catch (Exception e) {
            return true;
        }
    }

    private static byte[] readLimited(InputStream input, int limit) throws Exception {
        try {
            java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int read;
            while ((read = input.read(buffer)) > 0) {
                if (out.size() + read > limit) return null;
                out.write(buffer, 0, read);
            }
            return out.toByteArray();
        } finally {
            try { input.close(); } catch (Exception ignored) { }
        }
    }

    private static String hex(byte[] data) {
        StringBuilder sb = new StringBuilder(data.length * 2);
        for (byte b : data) sb.append(String.format(Locale.US, "%02x", b & 0xff));
        return sb.toString();
    }
}
