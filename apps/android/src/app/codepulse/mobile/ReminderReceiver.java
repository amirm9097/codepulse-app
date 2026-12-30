package app.codepulse.mobile;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Alarm tick and boot receiver for closed-app reminders. */
public class ReminderReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        try {
            NativeStore store = new NativeStore(context);
            ClosedReminders.schedule(context, store);
            if (intent != null && ClosedReminders.ACTION_TICK.equals(intent.getAction())) {
                Notifier notifier = new Notifier(context, store);
                ClosedReminders.run(context, store, notifier);
                CodepulseWidget.updateAll(context);
            }
        } catch (Exception ignored) {
            // Never crash the system broadcast.
        }
    }
}
