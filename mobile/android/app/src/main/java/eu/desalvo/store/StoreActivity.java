package eu.desalvo.store;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputType;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import com.journeyapps.barcodescanner.*;
import org.json.JSONObject;
import java.io.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.Arrays;

public final class StoreActivity extends Activity {
    private static final int PICK=1, SCAN=2, ROOM=3, DOWNLOAD=4, PERMIT=5, PHOTO=6, EXPORT=7;
    private Exports exports;
    private Uri picture;
    private File snapshot;
    private static final int GREEN=Color.rgb(16,56,46);
    private WebView web;
    private String base, pendingUrl, pendingCookie;
    private int action, page, launched;
    private PermissionRequest media;
    private ValueCallback<Uri[]> files;
    private boolean trusted(String url) {
        return base!=null && url!=null && base.equals(Server.origin(url));
    }
    private void notice(int id) { Toast.makeText(this,id,Toast.LENGTH_LONG).show(); }
    private void home() { if (base!=null) web.loadUrl(base+"/"); else settings(); }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        base=Server.configure(getPreferences(0).getString("server",""));
        LinearLayout root=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(GREEN);
        root.setOnApplyWindowInsetsListener((v,i)->{
            v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),
                         i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());
            return i;
        });
        web=new WebView(this);
        WebSettings prefs=web.getSettings();
        prefs.setAllowFileAccess(false);
        prefs.setAllowContentAccess(false);
        prefs.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        prefs.setJavaScriptEnabled(true);
        prefs.setDomStorageEnabled(true);
        prefs.setCacheMode(WebSettings.LOAD_NO_CACHE);
        prefs.setUserAgentString(prefs.getUserAgentString()+" StoreOrganizerMobile/1");
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        exports=new Exports(this,web,base,EXPORT);
        web.setWebChromeClient(new Chrome());
        web.setWebViewClient(new Client());
        web.setDownloadListener((url,ua,cd,type,size)->{
            if (!trusted(url) || pendingUrl!=null) { notice(R.string.save_error); return; }
            pendingUrl=url;
            pendingCookie=CookieManager.getInstance().getCookie(url);
            Intent out=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                .setType(type==null?"application/octet-stream":type)
                .putExtra(Intent.EXTRA_TITLE,URLUtil.guessFileName(url,cd,type));
            try { startActivityForResult(out,DOWNLOAD); }
            catch (ActivityNotFoundException ex) { pendingUrl=pendingCookie=null; notice(R.string.save_error); }
        });
        root.addView(web,new LinearLayout.LayoutParams(-1,0,1));
        LinearLayout bar=new LinearLayout(this);
        for (int id:new int[]{R.string.undo_button,R.string.home_button,R.string.address}) {
            Button button=new Button(this,null,android.R.attr.borderlessButtonStyle);
            button.setText(id);
            button.setTextColor(Color.WHITE);
            button.setAllCaps(false);
            button.setOnClickListener(v->{
                if(id==R.string.address) settings();
                else if(id==R.string.home_button) home();
                else if(web.canGoBack()) web.goBack();
            });
            bar.addView(button,new LinearLayout.LayoutParams(0,-2,1));
        }
        root.addView(bar);
        setContentView(root);
        home();
    }
    @Override public void onBackPressed() {
        if(web.canGoBack()) web.goBack(); else super.onBackPressed();
    }
    private void settings() {
        EditText url=new EditText(this);
        url.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);
        url.setText(base==null?"https://":base);
        url.setSelection(url.length());
        LinearLayout prompt=new LinearLayout(this);
        prompt.setOrientation(LinearLayout.VERTICAL);
        int inset=Math.round(16*getResources().getDisplayMetrics().density);
        prompt.setPadding(inset,0,inset,0);
        prompt.addView(url);
        new Welcome(this).addTo(prompt);
        ScrollView scroll=new ScrollView(this);
        scroll.addView(prompt);
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle(R.string.address).setView(scroll)
            .setPositiveButton(R.string.connect,null).setNegativeButton(R.string.cancel,null).show();
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
            String value=Server.configure(url.getText().toString().trim());
            if(value==null) { url.setError(getString(R.string.invalid)); return; }
            dialog.dismiss();
            if(value.equals(base)) { home(); return; }
            Runnable connect=()->{
                getPreferences(0).edit().putString("server",value).apply();
                base=null;
                web.stopLoading();
                web.clearCache(true);
                WebStorage.getInstance().deleteAllData();
                CookieManager.getInstance().removeAllCookies(cleared->recreate());
            };
            if(base==null) connect.run();
            else new AlertDialog.Builder(this).setMessage(R.string.switch_server)
                .setNegativeButton(R.string.cancel,null).setPositiveButton(android.R.string.ok,(d,i)->connect.run()).show();
        });
    }
    private final class Client extends WebViewClient {
        @Override public void onPageStarted(WebView view,String url,android.graphics.Bitmap icon) {
            page++;
            exports.close("cancel");
            if(!trusted(url)) view.stopLoading();
        }
        @Override public void onReceivedError(WebView view,WebResourceRequest req,WebResourceError e) {
            if(req.isForMainFrame()) notice(R.string.offline);
        }
        @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest req) {
            Uri uri=req.getUrl();
            String url=uri.toString();
            if(trusted(url)) return false;
            if(req.isForMainFrame() && req.hasGesture() && trusted(w.getUrl())) {
                String path=Uri.parse(w.getUrl()).getPath();
                if(url.equals("storeorganizer://scan") && "/reader".equals(path)) capture(SCAN);
                else if(url.equals("storeorganizer://room") && "/work/mapper".equals(path)) capture(ROOM);
                else if(Server.origin(url)!=null) {
                    try { startActivity(new Intent(Intent.ACTION_VIEW,uri)); }
                    catch(ActivityNotFoundException e) { notice(R.string.offline); }
                }
            }
            return true;
        }
    }
    private final class Chrome extends WebChromeClient {
        @Override public void onPermissionRequest(PermissionRequest r) {
            if(!trusted(r.getOrigin().toString()) || !trusted(web.getUrl()) || media!=null || action!=0) {
                r.deny(); return;
            }
            ArrayList<String> permissions=new ArrayList<>();
            for(String resource:r.getResources()) {
                if(PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(resource)) permissions.add(Manifest.permission.CAMERA);
                else if(PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(resource)) permissions.add(Manifest.permission.RECORD_AUDIO);
                else { r.deny(); return; }
            }
            launched=page;
            media=r;
            requestPermissions(permissions.toArray(new String[0]),PERMIT);
        }
        @Override public void onPermissionRequestCanceled(PermissionRequest r) { if(r==media) media=null; }
        @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,FileChooserParams params) {
            if(!trusted(view.getUrl()) || files!=null) return false;
            files=callback;
            launched=page;
            if(params.isCaptureEnabled() && Arrays.stream(params.getAcceptTypes()).anyMatch(t->t.startsWith("image/"))) {
                capture(PHOTO);
                return true;
            }
            try { startActivityForResult(params.createIntent(),PICK); }
            catch(ActivityNotFoundException ex) { files=null; callback.onReceiveValue(null); }
            return true;
        }
    }
    private void capture(int kind) {
        if(media!=null || action!=0) {
            if(kind==PHOTO) finishFile(null);
            return;
        }
        launched=page;
        action=kind;
        requestPermissions(new String[]{Manifest.permission.CAMERA},PERMIT);
    }
    @Override public void onRequestPermissionsResult(int code,String[] permissions,int[] results) {
        super.onRequestPermissionsResult(code,permissions,results);
        if(code!=PERMIT) return;
        boolean granted=launched==page && trusted(web.getUrl()) && results.length>0;
        for(int r:results) granted &= r==PackageManager.PERMISSION_GRANTED;
        int kind=action;
        action=0;
        if(media!=null) {
            if(granted) media.grant(media.getResources()); else media.deny();
            media=null;
        } else if(!granted) {
            if(kind==PHOTO) finishFile(null);
            notice(R.string.camera_error);
        } else if(kind==PHOTO) {
            try {
                clearPhoto();
                File dir=new File(getCacheDir(),"capture");
                dir.mkdirs();
                snapshot=File.createTempFile("photo",".jpg",dir);
                picture=androidx.core.content.FileProvider.getUriForFile(this,getPackageName()+".photos",snapshot);
                startActivityForResult(new Intent(android.provider.MediaStore.ACTION_IMAGE_CAPTURE)
                    .putExtra(android.provider.MediaStore.EXTRA_OUTPUT,picture)
                    .addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION|Intent.FLAG_GRANT_READ_URI_PERMISSION),PHOTO);
            } catch(Exception e) {
                finishFile(null);
                clearPhoto();
                notice(R.string.camera_error);
            }
        }
        else if(kind==SCAN) {
            ScanOptions options=new ScanOptions().setBeepEnabled(false).setOrientationLocked(false)
                .setBarcodeImageEnabled(false).setPrompt(getString(R.string.prompt_scan));
            startActivityForResult(options.createScanIntent(this),SCAN);
        } else if(kind==ROOM) startActivityForResult(new Intent(this,MeasureActivity.class),ROOM);
    }
    private void clearPhoto() {
        if(snapshot!=null) snapshot.delete();
        snapshot=null; picture=null;
    }
    private void finishFile(Uri[] result) {
        if(files!=null) files.onReceiveValue(result);
        files=null;
    }
    @Override protected void onActivityResult(int request,int result,Intent data) {
        super.onActivityResult(request,result,data);
        boolean ok=result==RESULT_OK && data!=null;
        if(request==EXPORT) {
            exports.selected(ok?data.getData():null);
            return;
        }
        if(request==PHOTO) {
            if(result==RESULT_OK && picture!=null && trusted(web.getUrl()) && launched==page)
                finishFile(new Uri[]{picture});
            else { finishFile(null); clearPhoto(); }
            return;
        }
        if(request==DOWNLOAD) {
            String url=pendingUrl, cookie=pendingCookie;
            pendingUrl=pendingCookie=null;
            if(ok && trusted(url) && data.getData()!=null) save(data.getData(),url,cookie);
            return;
        }
        ok &= trusted(web.getUrl()) && launched==page;
        if(request==PICK && files!=null) {
            Uri[] uris=ok?WebChromeClient.FileChooserParams.parseResult(result,data):null;
            if(uris!=null && Arrays.stream(uris).anyMatch(u->!"content".equals(u.getScheme()))) uris=null;
            files.onReceiveValue(uris);
            files=null;
        } else if(ok && request==SCAN) {
            String code=data.getStringExtra("SCAN_RESULT");
            if(code!=null && code.length()<=4096)
                web.evaluateJavascript("window.storeScan?.("+JSONObject.quote(code)+")",null);
        } else if(ok && request==ROOM) {
            float[] dims=data.getFloatArrayExtra("room");
            if(dims!=null && dims.length==3)
                web.evaluateJavascript("window.storeRoom?.("+Arrays.toString(dims)+")",null);
        }
    }
    private void save(Uri to,String url,String cookie) {
        new Thread(()->{
            HttpURLConnection con=null;
            try {
                con=(HttpURLConnection)new URL(url).openConnection();
                con.setInstanceFollowRedirects(false);
                con.setConnectTimeout(15000);
                con.setReadTimeout(60000);
                if(cookie!=null) con.setRequestProperty("Cookie",cookie);
                if(con.getResponseCode()!=200) throw new IOException();
                try(InputStream in=con.getInputStream(); OutputStream out=getContentResolver().openOutputStream(to)) {
                    byte[] buf=new byte[32768];
                    for(int n;(n=in.read(buf))!=-1;) out.write(buf,0,n);
                }
            } catch(Exception e) { runOnUiThread(()->notice(R.string.save_error)); }
            finally { if(con!=null) con.disconnect(); }
        }).start();
    }
    @Override protected void onPause() {
        CookieManager.getInstance().flush();
        super.onPause();
    }
    @Override protected void onDestroy() {
        if(files!=null) files.onReceiveValue(null);
        exports.destroy();
        clearPhoto();
        web.destroy();
        super.onDestroy();
    }
}
