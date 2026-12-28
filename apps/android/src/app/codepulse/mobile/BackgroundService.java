package app.codepulse.mobile;

import android.app.Service;
import android.content.Intent;
import android.os.IBinder;

/**
 * Keeps the app process alive so the existing notification poll can continue
 * while the app is hidden. The poll uses the page bridge, so the web session
 * stays inside the WebView. Android shows a small persistent notification.
 */
public class BackgroundService extends Service {
    public static final int NOTIFICATION_ID = 8801;

    @Override
    public void onCreate() {
        super.onCreate();
        startAsForeground();
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        startAsForeground();
        return START_NOT_STICKY;
    }

    private void startAsForeground() {
        try {
            Notifier notifier = new Notifier(this, new NativeStore(this));
            startForeground(NOTIFICATION_ID, notifier.backgroundNotification());
        } catch (Exception ignored) {
            // The app still works when Android refuses the foreground service.
        }
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
