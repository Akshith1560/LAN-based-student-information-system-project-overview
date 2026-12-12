package org.campusos.portable;

import android.app.Activity;
import android.os.Bundle;
import android.content.Intent;
import android.content.Context;
import android.net.Uri;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.LinkProperties;
import android.net.LinkAddress;
import android.graphics.Typeface;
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
import java.util.LinkedHashMap;
import java.util.ArrayList;

public class MainActivity extends Activity {
    private static final ExecutorService worker=Executors.newSingleThreadExecutor();
    private static String status="Server stopped.";
    private static boolean running=false;
    private TextView output;
    private Button start,stop,open,refresh,check;
    private Switch lan;
    private Spinner selector;
    private EditText manual;
    private ArrayList<String> ips=new ArrayList<>();
    private PyObject bridge(){
        if(!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
        return Python.getInstance().getModule("campus_runtime.android_bridge");
    }
    private LinkedHashMap<String,String> addresses(){
        LinkedHashMap<String,String> found=new LinkedHashMap<>();
        try {
            ConnectivityManager cm=(ConnectivityManager)getSystemService(Context.CONNECTIVITY_SERVICE);
            for(Network network:cm.getAllNetworks()){
                NetworkCapabilities caps=cm.getNetworkCapabilities(network);
                if(caps==null||caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN))continue;
                boolean wifi=caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI);
                boolean ethernet=caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET);
                if(!wifi&&!ethernet)continue;
                LinkProperties lp=cm.getLinkProperties(network);
                if(lp==null)continue;
                for(LinkAddress link:lp.getLinkAddresses()){
                    InetAddress a=link.getAddress();
                    if(a instanceof Inet4Address&&a.isSiteLocalAddress())
                        found.put(a.getHostAddress(),(wifi?"Wi-Fi":"Ethernet")+" · "+lp.getInterfaceName());
                }
            }
        }catch(Exception ignored){}
        try {
            Enumeration<NetworkInterface> interfaces=NetworkInterface.getNetworkInterfaces();
            while(interfaces!=null&&interfaces.hasMoreElements()){
                NetworkInterface n=interfaces.nextElement();
                if(!n.isUp()||n.isLoopback()||n.isVirtual())continue;
                String name=n.getName();
                if(!(name.startsWith("wlan")||name.startsWith("ap")||name.startsWith("eth")||name.startsWith("swlan")))continue;
                Enumeration<InetAddress> addrs=n.getInetAddresses();
                while(addrs.hasMoreElements()){
                    InetAddress a=addrs.nextElement();
                    if(a instanceof Inet4Address&&a.isSiteLocalAddress())
                        found.putIfAbsent(a.getHostAddress(),"Local adapter · "+name);
                }
            }
        }catch(Exception ignored){}
        return found;
    }
    private void refreshAddresses(){
        LinkedHashMap<String,String> found=addresses();
        ips=new ArrayList<>(found.keySet());
        ArrayList<String> labels=new ArrayList<>();
        for(String ip:ips)labels.add(found.get(ip)+" · "+ip);
        if(labels.isEmpty())labels.add("No eligible adapter found; enter Wi-Fi IPv4 manually");
        ArrayAdapter<String> adapter=new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,labels);
        selector.setAdapter(adapter);
    }
    private void display(){
        output.setText(status);
        if(running)getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        start.setEnabled(!running);stop.setEnabled(running);open.setEnabled(running);
        check.setEnabled(running);refresh.setEnabled(!running);selector.setEnabled(!running);
        manual.setEnabled(!running);lan.setEnabled(!running);
    }
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        ScrollView scroll=new ScrollView(this);
        LinearLayout box=new LinearLayout(this);box.setOrientation(LinearLayout.VERTICAL);box.setPadding(32,44,32,32);
        TextView title=new TextView(this);title.setText("CampusOS Server 2.0.2");title.setTextSize(29);title.setTypeface(null,Typeface.BOLD);box.addView(title);
        TextView note=new TextView(this);note.setText("Experimental native host · Synthetic records only\nConnect phone and laptop to the same approved Wi-Fi. Enable LAN access and select the phone's Wi-Fi address. Keep this app open during testing. No internet or port forwarding required.");note.setPadding(0,16,0,16);box.addView(note);
        lan=new Switch(this);lan.setText("Enable LAN access (private network only)");lan.setChecked(false);box.addView(lan);
        selector=new Spinner(this);box.addView(selector);
        refresh=new Button(this);refresh.setText("Refresh network interfaces");box.addView(refresh);
        manual=new EditText(this);manual.setSingleLine(true);manual.setHint("Optional: phone Wi-Fi IPv4 (overrides selection)");box.addView(manual);
        start=new Button(this);start.setText("Start server");box.addView(start);
        stop=new Button(this);stop.setText("Stop server");box.addView(stop);
        check=new Button(this);check.setText("Check local and LAN listeners");box.addView(check);
        open=new Button(this);open.setText("Open administrator portal");box.addView(open);
        output=new TextView(this);output.setTextIsSelectable(true);output.setPadding(0,24,0,16);box.addView(output);
        scroll.addView(box);setContentView(scroll);refreshAddresses();display();
        refresh.setOnClickListener(v->refreshAddresses());
        start.setOnClickListener(v->{
            String override=manual.getText().toString().trim();
            int selected=selector.getSelectedItemPosition();
            String ip=lan.isChecked()?(!override.isEmpty()?override:(selected>=0&&selected<ips.size()?ips.get(selected):"")):"";
            if(lan.isChecked()&&ip.isEmpty()){output.setText("No eligible private Wi-Fi/Ethernet address. Check Wi-Fi settings or use local-only mode.");return;}
            start.setEnabled(false);stop.setEnabled(false);lan.setEnabled(false);refresh.setEnabled(false);selector.setEnabled(false);manual.setEnabled(false);output.setText("Starting...");
            worker.execute(()->{
                try{status=bridge().callAttr("start",getFilesDir().getAbsolutePath(),ip).toString();running=true;}
                catch(Exception e){status="Startup failed: "+e.getClass().getSimpleName()+"\n"+String.valueOf(e.getMessage())+"\nCheck the selected phone address and whether another server is using port 8000.";running=false;}
                runOnUiThread(this::display);
            });
        });
        check.setOnClickListener(v->{check.setEnabled(false);worker.execute(()->{
            try{String result=bridge().callAttr("diagnostics").toString();runOnUiThread(()->{output.setText(status+"\n\n"+result);check.setEnabled(running);});}
            catch(Exception e){runOnUiThread(()->{output.setText(status+"\nListener check failed: "+e.getMessage());check.setEnabled(running);});}
        });});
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
