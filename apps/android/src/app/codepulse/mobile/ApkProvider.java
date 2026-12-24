package app.codepulse.mobile;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;

/**
 * Read-only content provider for the downloaded update APK.
 * Android 7 and newer do not let an app pass a file:// URI to the package
 * installer, so the updater shares the verified APK through a content:// URI.
 * The provider is not exported; the installer gets read access only through
 * the intent grant flag.
 */
public class ApkProvider extends ContentProvider {
    public static final String AUTHORITY = "app.codepulse.mobile.files";
    private static final String MIME_APK = "application/vnd.android.package-archive";

    public static File updatesDir(Context context) {
        return new File(context.getFilesDir(), "updates");
    }

    public static Uri uriFor(Context context, File file) {
        return new Uri.Builder()
                .scheme("content")
                .authority(AUTHORITY)
                .appendPath("updates")
                .appendPath(file.getName())
                .build();
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public String getType(Uri uri) {
        return MIME_APK;
    }

    @Override
    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (uri == null || mode == null || !mode.equals("r")) {
            throw new FileNotFoundException("Read-only provider");
        }
        Context context = getContext();
        if (context == null) throw new FileNotFoundException("No context");
        String name = uri.getLastPathSegment();
        if (name == null || name.isEmpty() || name.contains("/") || name.contains("\\") || name.contains("..")) {
            throw new FileNotFoundException("Invalid file name");
        }
        File dir = updatesDir(context);
        File file = new File(dir, name);
        try {
            String dirPath = dir.getCanonicalPath() + File.separator;
            if (!file.getCanonicalPath().startsWith(dirPath)) {
                throw new FileNotFoundException("File is outside the update folder");
            }
        } catch (IOException e) {
            throw new FileNotFoundException("Invalid path");
        }
        if (!file.isFile()) throw new FileNotFoundException("Update file not found");
        return ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override
    public Cursor query(Uri uri, String[] projection, String selection, String[] selectionArgs, String sortOrder) {
        return null;
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        throw new UnsupportedOperationException("Read-only provider");
    }

    @Override
    public int delete(Uri uri, String selection, String[] selectionArgs) {
        return 0;
    }

    @Override
    public int update(Uri uri, ContentValues values, String selection, String[] selectionArgs) {
        return 0;
    }
}
