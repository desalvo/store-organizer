package eu.desalvo.store;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

/** Guides available from Server Setup without signing in. */
final class Welcome {
    private static final String PROJECT="https://github.com/desalvo/store-organizer";
    private static final String GUIDES="https://desalvo.github.io/store-organizer/manuali/";
    private static final int INK=0xff10382e, GREEN=0xff146653, MUTED=0xff49675e;
    private final Activity host;
    Welcome(Activity host) {
        this.host=host;
    }
    private String text(int id) { return StoreActivity.localized(host).getString(id); }
    private int dp(int value) { return Math.round(value*host.getResources().getDisplayMetrics().density); }
    private LinearLayout column() {
        LinearLayout layout=new LinearLayout(host);
        layout.setOrientation(LinearLayout.VERTICAL);
        return layout;
    }
    private TextView label(String value,int sp,boolean bold) {
        TextView v=new TextView(host);
        v.setText(value);
        v.setTextSize(sp);
        v.setTextColor(bold?INK:MUTED);
        if(bold) v.setTypeface(Typeface.DEFAULT_BOLD);
        v.setPadding(0,dp(5),0,dp(5));
        return v;
    }
    private Button button(String title,View.OnClickListener action) {
        Button b=new Button(host,null,android.R.attr.borderlessButtonStyle);
        b.setText(title);
        b.setTextColor(GREEN);
        b.setAllCaps(false);
        b.setMinHeight(dp(48));
        b.setOnClickListener(action);
        return b;
    }
    private void dialog(int title, LinearLayout body) {
        ScrollView scroll=new ScrollView(host);
        body.setPadding(dp(20),dp(10),dp(20),dp(8));
        scroll.addView(body);
        AlertDialog sheet=new AlertDialog.Builder(host).setTitle(text(title)).setView(scroll)
                .setPositiveButton(text(R.string.done_button),null).create();
        sheet.getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
        sheet.show();
    }
    private Button link(String title,String target) {
        Button link=button(title,v->{
            try { host.startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(target))); }
            catch(ActivityNotFoundException e) { Toast.makeText(host,R.string.offline,Toast.LENGTH_LONG).show(); }
        });
        link.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
        link.setPadding(0,0,0,0);
        return link;
    }
    void about() {
        LinearLayout body=column();
        android.widget.ImageView logo=new android.widget.ImageView(host);
        logo.setImageResource(R.drawable.store_logo);
        int side=Math.round(48*host.getResources().getDisplayMetrics().density);
        body.addView(logo,side,side);
        body.addView(label("Store Organizer",22,true));
        body.addView(label(text(R.string.about_version)+" "+BuildConfig.VERSION_NAME+" · Build "+BuildConfig.VERSION_CODE,16,true));
        body.addView(label(text(R.string.about_creator)+" · Alessandro De Salvo",16,false));
        body.addView(label("EUPL-1.2",14,false));
        body.addView(label(text(R.string.about_manuals),17,true));
        body.addView(link(text(R.string.about_mobile),GUIDES+"app/"));
        body.addView(link(text(R.string.about_user),GUIDES+"utente/"));
        body.addView(link(text(R.string.about_admin),GUIDES+"amministratore/"));
        body.addView(link(text(R.string.about_agid),GUIDES+"agid/"));
        body.addView(link(text(R.string.about_mirror),PROJECT+"/tree/main/docs"));
        body.addView(label(text(R.string.about_project),17,true));
        body.addView(link(PROJECT,PROJECT));
        dialog(R.string.about_title,body);
    }
}
