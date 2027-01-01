package eu.desalvo.store;

import org.junit.Test;
import static org.junit.Assert.*;

public class ServerTest {
    @Test public void restrictOrigins() {
        assertEquals("https://store:444", Server.configure("https://STORE:444/"));
        assertEquals("https://store", Server.origin("https://STORE:443/path?p=1"));
        for(String url : new String[]{"file:///a","http://store","https://host@store","https://store:65536",
                "https://store/login","https://store?secret","https://store\\@other","https://store/#x"})
            assertNull(url,Server.configure(url));
    }
    @Test public void rotateAndRejectSkew() {
        float[][] p={{2,0,1},{2,0,7},{-1,0,7},{2,2.7f,1}};
        assertArrayEquals(new float[]{6,3,2.7f},Server.dimensions(p),0.001f);
        p[2][2]=4;
        assertNull(Server.dimensions(p));
        p[2][2]=7;
        p[1][1]=1;
        assertNull(Server.dimensions(p));
    }
}
