package com.mappingsoft.appmapping

import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.view.View
import android.widget.Button
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import com.mappingsoft.appmapping.model.DiscoveredDevice
import com.mappingsoft.appmapping.network.PingScanner
import com.mappingsoft.appmapping.ui.DeviceAdapter
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch

class MainActivity : AppCompatActivity() {
    private lateinit var scanButton: Button
    private lateinit var progressBar: ProgressBar
    private lateinit var statusLabel: TextView
    private lateinit var devicesList: RecyclerView

    private lateinit var deviceAdapter: DeviceAdapter
    private lateinit var pingScanner: PingScanner
    private var scanJob: Job? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        scanButton = findViewById(R.id.btnScan)
        progressBar = findViewById(R.id.progressScan)
        statusLabel = findViewById(R.id.tvStatus)
        devicesList = findViewById(R.id.recyclerDevices)

        pingScanner = PingScanner(applicationContext)
        deviceAdapter = DeviceAdapter(::openDevicePanel)
        devicesList.layoutManager = LinearLayoutManager(this)
        devicesList.adapter = deviceAdapter

        statusLabel.text = getString(R.string.status_idle)

        scanButton.setOnClickListener {
            runScan()
        }
    }

    private fun runScan() {
        if (scanJob?.isActive == true) {
            return
        }

        setLoading(true)
        scanJob = lifecycleScope.launch {
            statusLabel.text = getString(R.string.status_scanning, DEFAULT_PORT)
            try {
                val devices = pingScanner.scan(DEFAULT_PORT)
                deviceAdapter.submitList(devices)
                statusLabel.text = if (devices.isEmpty()) {
                    getString(R.string.status_no_devices, DEFAULT_PORT)
                } else {
                    getString(R.string.status_found_devices, devices.size)
                }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                statusLabel.text = getString(
                    R.string.status_scan_error,
                    error.message ?: getString(R.string.unknown_error)
                )
            } finally {
                setLoading(false)
            }
        }
    }

    private fun setLoading(loading: Boolean) {
        scanButton.isEnabled = !loading
        progressBar.visibility = if (loading) View.VISIBLE else View.GONE
    }

    private fun openDevicePanel(device: DiscoveredDevice) {
        val target = Uri.parse("http://${device.ip}:${device.port}")
        val intent = Intent(Intent.ACTION_VIEW, target)
        try {
            startActivity(intent)
        } catch (_: ActivityNotFoundException) {
            Toast.makeText(this, R.string.browser_not_available, Toast.LENGTH_SHORT).show()
        }
    }

    override fun onDestroy() {
        scanJob?.cancel()
        super.onDestroy()
    }

    private companion object {
        const val DEFAULT_PORT = 5000
    }
}
