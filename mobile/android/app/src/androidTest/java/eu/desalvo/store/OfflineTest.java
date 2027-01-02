package eu.desalvo.store;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Intent;
import android.os.SystemClock;
import android.view.View;
import android.view.ViewGroup;
import android.view.accessibility.AccessibilityNodeInfo;
import android.webkit.WebView;
import androidx.test.platform.app.InstrumentationRegistry;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;
import org.junit.Test;
import static org.junit.Assert.*;

/** Runs in a separate test APK on a clean emulator. No debug bridge in the client. */
public final class OfflineTest {
    private final Instrumentation driver = InstrumentationRegistry.getInstrumentation();
    private Activity activity;

    private WebView visibleView(View v) {
        if (!v.isShown()) return null;
        if (v instanceof WebView) return (WebView)v;
        if (v instanceof ViewGroup) {
            ViewGroup group = (ViewGroup)v;
            for (int i=0; i<group.getChildCount(); i++) {
                WebView found = visibleView(group.getChildAt(i));
                if (found != null) return found;
            }
        }
        return null;
    }

    private String evaluate(String expr) throws Exception {
        ArrayBlockingQueue<String> answer = new ArrayBlockingQueue<>(1);
        driver.runOnMainSync(() -> {
            WebView web = visibleView(activity.getWindow().getDecorView());
            if (web == null) answer.offer("waiting");
            else web.evaluateJavascript("(()=>{" + expr + "})()", value -> answer.offer(String.valueOf(value)));
        });
        return answer.poll(10,TimeUnit.SECONDS);
    }

    private void check(String expr) throws Exception {
        assertEquals(expr,"true",evaluate(expr));
    }

    @Test public void setupAndInventory() throws Exception {
        Intent launch = new Intent(driver.getTargetContext(),StoreActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        activity = driver.startActivitySync(launch);
        try {
            long until = SystemClock.elapsedRealtime()+45000;
            String ready;
            do {
                SystemClock.sleep(350);
                ready = evaluate("return [document.readyState, typeof window.boot, !!document.getElementById('target')]");
            } while ((ready==null || !ready.endsWith(",true]")) && SystemClock.elapsedRealtime()<until);
            assertTrue("Local page did not start: " + ready, ready!=null && ready.endsWith(",true]"));
            check("const a=$('#target'); return a.type==='url' && a.placeholder==='https://' && !a.disabled && " +
                  "a.getBoundingClientRect().width>100 && a.getBoundingClientRect().top<innerHeight && $('#connect').disabled");
            check("const a=$('#target'); a.value='http://store.invalid'; a.oninput(); return $('#connect').disabled");
            check("const a=$('#target'); a.value='https://store.invalid'; a.oninput(); return !$('#connect').disabled");
            check("$('#demo').click(); return document.querySelectorAll('.stock-metrics strong')[1].textContent==='16'");
            check("const site=$('#site'); site.value='1'; site.dispatchEvent(new Event('change',{bubbles:true})); " +
                  "return document.querySelectorAll('.stock-metrics strong')[1].textContent==='23'");
            check("document.querySelectorAll('.choose-item')[2].click(); " +
                  "$('dialog[open] .sample-stepper button:last-child').click(); " +
                  "$('dialog[open] button[type=submit]').click(); " +
                  "return document.querySelectorAll('.stock-metrics strong')[1].textContent==='24'");
            check("$('#exit').click(); return $('#target').value===''");
            check("$('#demo').click(); const site=$('#site'); site.value='1'; " +
                  "site.dispatchEvent(new Event('change',{bubbles:true})); " +
                  "return document.querySelectorAll('.stock-metrics strong')[1].textContent==='23'");
            check("$('#exit').click(); $('#about').click(); return true");
            until = SystemClock.elapsedRealtime()+15000;
            do {
                SystemClock.sleep(400);
                AccessibilityNodeInfo dialog = driver.getUiAutomation().getRootInActiveWindow();
                if (dialog == null || dialog.findAccessibilityNodeInfosByText("Alessandro De Salvo").isEmpty()) continue;
                for (String item : new String[]{"Version 0.1.25","Build 25","Android, iPhone and iPad","User guide","Administrator guide"})
                    assertFalse(item,dialog.findAccessibilityNodeInfosByText(item).isEmpty());
                return;
            } while (SystemClock.elapsedRealtime()<until);
            fail("Missing native About sheet");
        } finally {
            driver.runOnMainSync(activity::finish);
        }
    }
}
