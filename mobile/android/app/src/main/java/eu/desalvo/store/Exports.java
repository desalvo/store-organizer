package eu.desalvo.store;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.util.Base64;
import android.webkit.WebView;
import androidx.webkit.*;
import java.util.Collections;
import java.io.OutputStream;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Save a server-generated POST response only after the user picks a document. */
final class Exports {
    private final ExecutorService io=Executors.newSingleThreadExecutor();
    private final Activity host;
    private JavaScriptReplyProxy sender;
    private OutputStream out;
    private int remaining;
    private boolean waiting;

    Exports(Activity host,WebView web,String origin,int request) {
        this.host=host;
        if(origin==null || !WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)) return;
        WebViewCompat.addWebMessageListener(web,"StoreDocument",Collections.singleton(origin),
            (view,msg,source,main,reply)->{
                if(!main || !origin.equals(Server.origin(view.getUrl())) ||
                        !origin.equals(Server.origin(source.toString())) ||
                        msg.getType()!=WebMessageCompat.TYPE_STRING) return;
                String value=msg.getData();
                if(value==null) return;
                if(sender==null && value.startsWith("save:") && value.length()<240) {
                    String[] fields=value.split(":",3);
                    if(fields.length!=3 || !fields[1].matches("[0-9]{1,8}")) return;
                    remaining=Integer.parseInt(fields[1]);
                    if(remaining<=0 || remaining>48*1024*1024) { reply.postMessage("error"); return; }
                    String name=fields[2].replaceAll("[^a-zA-Z0-9._-]","_");
                    sender=reply;
                    try {
                        host.startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT)
                            .addCategory(Intent.CATEGORY_OPENABLE).setType("application/octet-stream")
                            .putExtra(Intent.EXTRA_TITLE,name),request);
                    } catch(Exception e) { close("error"); }
                } else if(sender==reply && waiting) {
                    waiting=false;
                    if(!value.startsWith("data:") || value.length()>90000) { close("error"); return; }
                    int expected=Math.min(remaining,65536);
                    io.execute(()->{
                        try {
                            byte[] bytes=Base64.decode(value.substring(5),Base64.NO_WRAP);
                            if(bytes.length!=expected) throw new java.io.IOException();
                            out.write(bytes);
                            host.runOnUiThread(()->{
                                if(sender!=reply) return;
                                remaining-=expected;
                                if(remaining==0) close("done"); else next();
                            });
                        } catch(Exception e) { host.runOnUiThread(()->{if(sender==reply) close("error");}); }
                    });
                }
            });
    }
    void selected(Uri target) {
        if(sender==null) return;
        if(target==null) { close("cancel"); return; }
        JavaScriptReplyProxy current=sender;
        io.execute(()->{
            try {
                out=host.getContentResolver().openOutputStream(target);
                host.runOnUiThread(()->{if(sender==current) next();});
            } catch(Exception e) { host.runOnUiThread(()->{if(sender==current) close("error");}); }
        });
    }
    private void next() { waiting=true; sender.postMessage("next"); }
    void close(String result) {
        JavaScriptReplyProxy current=sender;
        if(current==null) return;
        waiting=false;
        sender=null;
        io.execute(()->{
            try {
                if(out!=null) out.close();
                host.runOnUiThread(()->current.postMessage(result));
            } catch(Exception e) { host.runOnUiThread(()->current.postMessage("error")); }
            finally { out=null; }
        });
    }
    void destroy() { close("cancel"); io.shutdown(); }
}
