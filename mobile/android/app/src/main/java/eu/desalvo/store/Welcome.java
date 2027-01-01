package eu.desalvo.store;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

/** Both dialogs can be opened from the server prompt without signing in. */
final class Welcome {
    private static final String PROJECT="https://github.com/desalvo/store-organizer";
    private static final String GUIDES="https://desalvo.github.io/store-organizer/manuali/";
    private static final int INK=0xff10382e, GREEN=0xff146653, MUTED=0xff49675e;
    private final Activity host;
    private final Samples samples;
    private int site;
    private LinearLayout cards;
    private EditText search;
    private TextView total;
    private Button main, lab;

    Welcome(Activity host) {
        this.host=host;
        samples=new Samples(text(R.string.demo_cable),text(R.string.demo_switch),text(R.string.demo_label));
    }
    private String text(int id) { return host.getString(id); }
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
        AlertDialog sheet=new AlertDialog.Builder(host).setTitle(title).setView(scroll)
                .setPositiveButton(R.string.done_button,null).create();
        sheet.getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
        sheet.show();
    }
    void addTo(LinearLayout prompt) {
        prompt.addView(button(text(R.string.demo),v->new Welcome(host).demo()));
        prompt.addView(button(text(R.string.about_title),v->about()));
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
    private void about() {
        LinearLayout body=column();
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
    private void demo() {
        LinearLayout body=column();
        body.setFocusableInTouchMode(true);
        body.addView(label(text(R.string.demo_note),14,false));
        LinearLayout sites=new LinearLayout(host);
        main=button("Default",v->{site=0; render();});
        lab=button(text(R.string.demo_lab),v->{site=1; render();});
        sites.addView(main,new LinearLayout.LayoutParams(0,-2,1));
        sites.addView(lab,new LinearLayout.LayoutParams(0,-2,1));
        body.addView(sites);
        search=new EditText(host);
        search.setSingleLine(true);
        search.setHint(R.string.demo_find);
        search.setTextSize(15);
        body.addView(search);
        total=label("",18,true);
        body.addView(total);
        cards=column();
        body.addView(cards);
        body.addView(button(text(R.string.demo_reset),v->{site=0; samples.reset(); search.setText(""); render();}));
        search.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int start,int count,int after) {}
            public void onTextChanged(CharSequence s,int start,int before,int count) {}
            public void afterTextChanged(Editable s) { render(); }
        });
        render();
        body.requestFocus();
        dialog(R.string.demo,body);
    }
    private void select(Button button,boolean active) {
        button.setSelected(active);
        button.setTextColor(active?Color.WHITE:INK);
        button.setBackgroundColor(active?GREEN:0xffe2efe9);
    }
    private void count() {
        total.setText(text(R.string.demo_stock)+" · "+samples.total(site,search.getText().toString()));
    }
    private void render() {
        select(main,site==0); select(lab,site==1);
        count();
        cards.removeAllViews();
        for(Samples.Lot lot:samples.visible(site,search.getText().toString())) {
            LinearLayout card=column();
            GradientDrawable bg=new GradientDrawable();
            bg.setCornerRadius(dp(14));
            bg.setColor(0xfff0f6f3);
            card.setBackground(bg);
            card.setPadding(dp(12),dp(8),dp(12),dp(4));
            card.addView(label(lot.name,17,true));
            card.addView(label(lot.code+"  ·  "+lot.id,14,false));
            card.addView(label(lot.location,14,false));
            LinearLayout row=new LinearLayout(host);
            row.setGravity(Gravity.CENTER_VERTICAL);
            TextView value=label("",16,true);
            Button minus=button("−",null),plus=button("+",null);
            minus.setContentDescription(text(R.string.demo_remove)+" "+lot.id);
            plus.setContentDescription(text(R.string.demo_add)+" "+lot.id);
            Runnable refresh=()->{
                value.setText(text(R.string.demo_qty)+"  "+lot.units());
                minus.setEnabled(lot.units()>0);
                plus.setEnabled(lot.units()<999);
                count();
            };
            minus.setOnClickListener(v->{lot.adjust(-1); refresh.run();});
            plus.setOnClickListener(v->{lot.adjust(1); refresh.run();});
            row.addView(value,new LinearLayout.LayoutParams(0,-2,1));
            row.addView(minus,dp(48),dp(48));
            row.addView(plus,dp(48),dp(48));
            card.addView(row);
            refresh.run();
            LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(-1,-2);
            params.setMargins(0,dp(8),0,dp(4));
            cards.addView(card,params);
        }
        if(cards.getChildCount()==0) cards.addView(label(text(R.string.demo_empty),16,false));
    }
}
