package eu.desalvo.store;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.opengl.GLSurfaceView;
import android.os.Bundle;
import android.view.Gravity;
import android.widget.*;
import com.google.ar.core.*;
import java.nio.*;
import org.json.*;
import javax.microedition.khronos.egl.EGLConfig;
import javax.microedition.khronos.opengles.GL10;
import static android.opengl.GLES20.*;
import static android.opengl.GLES11Ext.GL_TEXTURE_EXTERNAL_OES;

/** Four explicitly sampled world coordinates. No frame or anchor leaves the device. */
public final class MeasureActivity extends Activity implements GLSurfaceView.Renderer {
    private static final int[] LABELS={R.string.first,R.string.second,R.string.third,R.string.top};
    private final float[][] points=new float[4][];
    private final FloatBuffer quad=buffer(), uv=buffer();
    private Session session;
    private GLSurfaceView surface;
    private Button capture;
    private boolean installing, running;
    // Publish one capture per tap. Only the GL thread writes its samples.
    private static final class Capture {
        final float[][] hits=new float[Server.SAMPLES][];
        long timestamp;
        int size;
        boolean complete;
        JSONArray planes;
    }
    private volatile Capture pending;
    private int program, texture, width, height, count;

    private static FloatBuffer buffer() {
        return ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder()).asFloatBuffer();
    }
    @Override protected void attachBaseContext(android.content.Context ctx) {
        super.attachBaseContext(StoreActivity.localized(ctx));
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        FrameLayout root=new FrameLayout(this);
        root.setFitsSystemWindows(true);
        surface=new GLSurfaceView(this);
        surface.setEGLContextClientVersion(2);
        surface.setRenderer(this);
        surface.onPause();
        root.addView(surface);
        TextView cross=new TextView(this);
        cross.setText("⊕");
        cross.setTextSize(34);
        cross.setTextColor(Color.WHITE);
        cross.setShadowLayer(4,1,1,Color.BLACK);
        root.addView(cross,new FrameLayout.LayoutParams(-2,-2,Gravity.CENTER));
        Button back=new Button(this);
        back.setText(R.string.undo_button);
        back.setOnClickListener(v->{ if(pending!=null) { pending=null; label(); }
            else if(count==0) finish(); else { count--; label(); } });
        root.addView(back,new FrameLayout.LayoutParams(-2,-2,Gravity.TOP|Gravity.START));
        capture=new Button(this);
        label();
        capture.setOnClickListener(v->{
            capture.setEnabled(false);
            capture.setText(R.string.hold);
            Capture request=new Capture();
            pending=request;
            capture.postDelayed(()->finishCapture(request,null),1500);
        });
        root.addView(capture,new FrameLayout.LayoutParams(-1,-2,Gravity.BOTTOM));
        setContentView(root);
    }
    private void label() {
        capture.setText((count+1)+"/4 · "+getString(LABELS[count])+"\n"+getString(R.string.aim));
        capture.setEnabled(true);
    }
    private void fail() {
        if(isFinishing()) return;
        Toast.makeText(this,R.string.camera_error,Toast.LENGTH_LONG).show();
        finish();
    }
    @Override protected void onResume() {
        super.onResume();
        try {
            if(session==null) {
                if(ArCoreApk.getInstance().requestInstall(this,!installing)
                        ==ArCoreApk.InstallStatus.INSTALL_REQUESTED) { installing=true; return; }
                session=new Session(this);
                Config config=new Config(session);
                if(session.isDepthModeSupported(Config.DepthMode.AUTOMATIC))
                    config.setDepthMode(Config.DepthMode.AUTOMATIC);
                session.configure(config);
            }
            session.resume();
            running=true;
            surface.onResume();
        } catch(Exception e) { fail(); }
    }
    @Override protected void onPause() {
        if(pending!=null) { pending=null; label(); }
        if(running) { surface.onPause(); session.pause(); running=false; }
        super.onPause();
    }
    @Override protected void onDestroy() {
        if(session!=null) session.close();
        super.onDestroy();
    }
    private int shader(int type,String source) {
        int shader=glCreateShader(type);
        glShaderSource(shader,source);
        glCompileShader(shader);
        return shader;
    }
    @Override public void onSurfaceCreated(GL10 gl,EGLConfig config) {
        int[] id=new int[1];
        glGenTextures(1,id,0);
        texture=id[0];
        glBindTexture(GL_TEXTURE_EXTERNAL_OES,texture);
        glTexParameteri(GL_TEXTURE_EXTERNAL_OES,GL_TEXTURE_MIN_FILTER,GL_LINEAR);
        glTexParameteri(GL_TEXTURE_EXTERNAL_OES,GL_TEXTURE_MAG_FILTER,GL_LINEAR);
        program=glCreateProgram();
        glAttachShader(program,shader(GL_VERTEX_SHADER,
            "attribute vec2 p,t; varying vec2 uv; void main(){ gl_Position=vec4(p,0.,1.); uv=t; }"));
        glAttachShader(program,shader(GL_FRAGMENT_SHADER,
            "#extension GL_OES_EGL_image_external : require\nprecision mediump float; "+
            "uniform samplerExternalOES image; varying vec2 uv; void main(){gl_FragColor=texture2D(image,uv);}"));
        glBindAttribLocation(program,0,"p");
        glBindAttribLocation(program,1,"t");
        glLinkProgram(program);
        glGetProgramiv(program,GL_LINK_STATUS,id,0);
        if(id[0]==0) runOnUiThread(this::fail);
        quad.rewind();
        quad.put(new float[]{-1,-1,1,-1,-1,1,1,1});
    }
    @Override public void onSurfaceChanged(GL10 gl,int w,int h) {
        width=w; height=h;
        glViewport(0,0,w,h);
    }
    @Override public void onDrawFrame(GL10 gl) {
        if(session==null || width==0 || height==0) return;
        try {
            session.setDisplayGeometry(getWindowManager().getDefaultDisplay().getRotation(),width,height);
            session.setCameraTextureName(texture);
            Frame frame=session.update();
            quad.rewind(); uv.rewind();
            frame.transformCoordinates2d(Coordinates2d.OPENGL_NORMALIZED_DEVICE_COORDINATES,quad,
                Coordinates2d.TEXTURE_NORMALIZED,uv);
            quad.rewind(); uv.rewind();
            glUseProgram(program);
            glBindTexture(GL_TEXTURE_EXTERNAL_OES,texture);
            glEnableVertexAttribArray(0);
            glEnableVertexAttribArray(1);
            glVertexAttribPointer(0,2,GL_FLOAT,false,0,quad);
            glVertexAttribPointer(1,2,GL_FLOAT,false,0,uv);
            glDrawArrays(GL_TRIANGLE_STRIP,0,4);
            Capture request=pending;
            if(request!=null && !request.complete && frame.getTimestamp()>request.timestamp) {
                request.timestamp=frame.getTimestamp();
                float[] xyz=hit(frame);
                if(xyz==null) request.size=0;
                else request.hits[request.size++]=xyz;
                if(request.size==Server.SAMPLES) {
                    request.complete=true;
                    float[] point=Server.stablePoint(request.hits);
                    if(point!=null) request.planes=planes();
                    runOnUiThread(()->finishCapture(request,point));
                }
            }
        } catch(Exception e) { runOnUiThread(this::fail); }
    }
    // Snapshot the final tracked plane set on the GL thread. The matrix is
    // column-major in metres, with Y the plane normal (not always vertical).
    private JSONArray planes() throws JSONException {
        JSONArray out=new JSONArray();
        for(Plane plane:session.getAllTrackables(Plane.class)) {
            if(plane.getSubsumedBy()!=null || plane.getTrackingState()==TrackingState.STOPPED) continue;
            float[] pose=new float[16];
            plane.getCenterPose().toMatrix(pose,0);
            out.put(new JSONObject().put("id","ar"+out.length()).put("kind","surface")
                .put("category",plane.getType().name()).put("confidence",plane.getTrackingState().name())
                .put("transform",new JSONArray(pose)).put("width",plane.getExtentX())
                .put("depth",plane.getExtentZ()));
        }
        return out;
    }
    private float[] hit(Frame frame) {
        if(frame.getCamera().getTrackingState()!=TrackingState.TRACKING) return null;
        for(HitResult result:frame.hitTest(width/2f,height/2f)) {
            Trackable t=result.getTrackable();
            if(t.getTrackingState()==TrackingState.TRACKING &&
                    (t instanceof DepthPoint || (t instanceof Plane && ((Plane)t).isPoseInPolygon(result.getHitPose()))))
                return result.getHitPose().getTranslation();
        }
        return null;
    }
    private void finishCapture(Capture request,float[] point) {
        if(isFinishing() || request!=pending) return;
        pending=null;
        if(point!=null) points[count++]=point;
        if(count==4) {
            float[] dims=Server.dimensions(points);
            if(dims!=null) {
                try {
                    String scan=new JSONObject().put("source","ARCore").put("dimensions",new JSONArray(dims))
                        .put("points",new JSONArray(points)).put("detections",request.planes).toString();
                    if(scan.length()>500000) { fail(); return; }
                    setResult(RESULT_OK,new Intent().putExtra("scanGeometry",scan));
                } catch(JSONException e) { fail(); return; }
                finish();
                return;
            }
            point=null;
            count=0;
        }
        if(point==null) Toast.makeText(this,R.string.retry,Toast.LENGTH_SHORT).show();
        label();
    }
}
