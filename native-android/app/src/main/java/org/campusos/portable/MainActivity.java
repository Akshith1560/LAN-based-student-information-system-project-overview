package org.campusos.portable;

import android.app.Activity;
import android.os.Bundle;
import android.content.Intent;
import android.net.Uri;
import android.graphics.Typeface;
import android.view.View;
import android.widget.*;
import com.chaquo.python.Python;
import com.chaquo.python.PyObject;
import com.chaquo.python.android.AndroidPlatform;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;
import java.net.NetworkInterface;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.util.Enumeration;

public class MainActivity extends Activity {
    private static final ExecutorService worker=Executors.newSingleThreadExecutor();
    private static String status="Server stopped.";
    private static boolean running=false;
    private TextView output;
    private Button start,stop,open;
    private Switch lan;
    private PyObject bridge(){
        if(!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
        return Python.getInstance().getModule("campus_runtime.android_bridge");
    }
    private String privateAddress(){
        try {
            Enumeration<NetworkInterface> interfaces=NetworkInterface.getNetworkInterfaces();
            while(interfaces!=null && interfaces.hasMoreElements()){
                NetworkInterface n=interfaces.nextElement();
                if(!n.isUp()||n.isLoopback()||n.isVirtual())continue;
                String name=n.getName();
                if(!(name.startsWith("wlan")||name.startsWith("ap")||name.startsWith("eth")))continue;
                Enumeration<InetAddress> addrs=n.getInetAddresses();
                while(addrs.hasMoreElements()){
                    InetAddress a=addrs.nextElement();
                    if(a instanceof Inet4Address && a.isSiteLocalAddress())return a.getHostAddress();
                }
            }
        }catch(Exception ignored){}
        return "";
    }
    private void display(){
        output.setText(status);
        if(running)getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        start.setEnabled(!running);stop.setEnabled(running);open.setEnabled(running);
    }
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        ScrollView scroll=new ScrollView(this);
        LinearLayout box=new LinearLayout(this);box.setOrientation(LinearLayout.VERTICAL);box.setPadding(32,44,32,32);
        TextView title=new TextView(this);title.setText("CampusOS Server 2.0.1");title.setTextSize(29);title.setTypeface(null,Typeface.BOLD);box.addView(title);
        TextView note=new TextView(this);note.setText("Experimental native host • Synthetic records only\nStart locally or on an approved isolated Wi-Fi/Ethernet network. Keep the app running; Android can stop background processes.");note.setPadding(0,16,0,16);box.addView(note);
        lan=new Switch(this);lan.setText("Enable LAN access (private network only)");lan.setChecked(false);box.addView(lan);
        start=new Button(this);start.setText("Start server");box.addView(start);
        stop=new Button(this);stop.setText("Stop server");box.addView(stop);
        open=new Button(this);open.setText("Open administrator portal");box.addView(open);
        output=new TextView(this);output.setTextIsSelectable(true);output.setPadding(0,24,0,16);box.addView(output);
        scroll.addView(box);setContentView(scroll);display();
        start.setOnClickListener(v->{
            String ip=lan.isChecked()?privateAddress():"";
            if(lan.isChecked()&&ip.isEmpty()){output.setText("No eligible private Wi-Fi/Ethernet address. Connect to an approved network or use local-only mode.");return;}
            start.setEnabled(false);stop.setEnabled(false);output.setText("Starting...");
            worker.execute(()->{
                try{
                    status=bridge().callAttr("start",getFilesDir().getAbsolutePath(),ip).toString();
                    running=true;
                }catch(Exception e){status="Startup failed: "+e.getClass().getSimpleName()+"\n"+String.valueOf(e.getMessage())+"\nIf port 8000 is occupied, stop the other local server first.";running=false;}
                runOnUiThread(this::display);
            });
        });
        stop.setOnClickListener(v->{stop.setEnabled(false);worker.execute(()->{
            try{bridge().callAttr("stop");status="Server stopped.";running=false;}
            catch(Exception e){status="Stop did not complete. Close the application before restarting.";}
            runOnUiThread(this::display);
        });});
        open.setOnClickListener(v->{
            try{startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse("http://127.0.0.1:8000")));}
            catch(Exception e){output.setText(status+"\nOpen http://127.0.0.1:8000 in your browser.");}
        });
    }
}
