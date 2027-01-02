package eu.desalvo.store;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

/** Read the self-contained document. All inventory state is local to that document. */
final class Samples {
    static String read(InputStream in) throws IOException {
        ByteArrayOutputStream data=new ByteArrayOutputStream();
        byte[] buf=new byte[16384];
        for(int n;(n=in.read(buf))!=-1;) {
            if(data.size()+n>=2_000_000) throw new IOException("Oversized offline bundle");
            data.write(buf,0,n);
        }
        String html=new String(data.toByteArray(),StandardCharsets.UTF_8);
        if(!html.startsWith("<!doctype html>") || !html.endsWith("</html>"))
            throw new IOException("Incomplete offline bundle");
        return html;
    }
}
