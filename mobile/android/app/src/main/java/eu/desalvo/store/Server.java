package eu.desalvo.store;

import java.net.URI;
import java.util.Locale;

final class Server {
    static String origin(String address) {
        try {
            URI u = URI.create(address);
            if (!"https".equalsIgnoreCase(u.getScheme()) || u.getRawUserInfo()!=null
                    || u.getHost()==null || u.getPort()==0 || u.getPort()>65535) return null;
            return "https://"+u.getHost().toLowerCase(Locale.ROOT)
                + (u.getPort()<0 || u.getPort()==443 ? "" : ":"+u.getPort());
        } catch (IllegalArgumentException ex) { return null; }
    }

    static String configure(String address) {
        String origin = origin(address);
        if (origin==null) return null;
        URI u = URI.create(address);
        if (u.getRawQuery()!=null || u.getRawFragment()!=null ||
                !("".equals(u.getRawPath()) || "/".equals(u.getRawPath()))) return null;
        return origin;
    }

    static final int SAMPLES = 7;

    static float[] stablePoint(float[][] hits) {
        if (hits.length != SAMPLES) return null;
        float[] center = new float[3];
        float[] axis = new float[SAMPLES];
        for (int j=0; j<3; j++) {
            for (int i=0; i<SAMPLES; i++) {
                if (hits[i]==null || !Float.isFinite(hits[i][j])) return null;
                axis[i]=hits[i][j];
            }
            java.util.Arrays.sort(axis);
            center[j]=axis[SAMPLES/2];
        }
        int near=0;
        for (float[] hit : hits) {
            double x=hit[0]-center[0], y=hit[1]-center[1], z=hit[2]-center[2];
            if (x*x+y*y+z*z <= 0.04*0.04) near++;
        }
        return near >= 5 ? center : null;
    }

    static float[] dimensions(float[][] p) {
        float x=p[1][0]-p[0][0], z=p[1][2]-p[0][2];
        float a=p[2][0]-p[1][0], b=p[2][2]-p[1][2];
        double w=Math.hypot(x,z), d=Math.hypot(a,b);
        double h=p[3][1]-(p[0][1]+p[1][1]+p[2][1])/3;
        if (!(w>=0.1 && d>=0.1 && h>=0.1 && w<=1000 && d<=1000 && h<=1000)
                || Math.abs(x*a+z*b)>0.25*w*d
                || Math.abs(p[1][1]-p[2][1])>0.15
                || Math.abs(p[0][1]-p[1][1])>0.15 || Math.abs(p[0][1]-p[2][1])>0.15) return null;
        return new float[]{(float)w,(float)d,(float)h};
    }
}
