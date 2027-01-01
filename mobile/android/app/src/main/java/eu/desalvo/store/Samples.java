package eu.desalvo.store;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** All sample state belongs to one open demo. No preferences, WebView, account or network. */
final class Samples {
    static final class Lot {
        final String id, code, location, name;
        final int site, initial;
        private int units;
        Lot(int site, String id, String code, String location, String name, int units) {
            this.site=site;
            this.id=id;
            this.code=code;
            this.location=location;
            this.name=name;
            this.units=this.initial=units;
        }
        int units() { return units; }
        void adjust(int delta) {
            if (delta==1 && units<999) units++;
            else if (delta==-1 && units>0) units--;
        }
        boolean matches(String filter) {
            String query=filter.trim().toLowerCase(Locale.ROOT);
            for (String value:new String[]{id,code,location,name})
                if(value.toLowerCase(Locale.ROOT).contains(query)) return true;
            return false;
        }
    }

    private final Lot[] lots;
    Samples(String cable, String hub, String labels) {
        lots=new Lot[]{
            new Lot(0,"L-101","USB-C-2M","A · 01 · A12",cable,12),
            new Lot(0,"L-102","SW-8","A · 02 · B03",hub,4),
            new Lot(1,"L-201","USB-C-2M","B · 01 · C07",cable,3),
            new Lot(1,"L-202","LBL-50-30","B · 01 · C08",labels,20)
        };
    }
    void reset() { for(Lot lot:lots) lot.units=lot.initial; }
    List<Lot> visible(int site,String filter) {
        List<Lot> result=new ArrayList<>();
        for(Lot lot:lots) if(lot.site==site && lot.matches(filter)) result.add(lot);
        return result;
    }
    int total(int site,String filter) {
        int n=0;
        for(Lot lot:visible(site,filter)) n+=lot.units();
        return n;
    }
}
