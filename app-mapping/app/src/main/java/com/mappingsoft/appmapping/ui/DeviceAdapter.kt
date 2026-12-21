package com.mappingsoft.appmapping.ui

import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import androidx.recyclerview.widget.DiffUtil
import androidx.recyclerview.widget.ListAdapter
import androidx.recyclerview.widget.RecyclerView
import com.mappingsoft.appmapping.R
import com.mappingsoft.appmapping.model.DiscoveredDevice

class DeviceAdapter(
    private val onClick: (DiscoveredDevice) -> Unit
) : ListAdapter<DiscoveredDevice, DeviceAdapter.DeviceViewHolder>(DeviceDiffCallback()) {
    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): DeviceViewHolder {
        val view = LayoutInflater.from(parent.context)
            .inflate(R.layout.item_device, parent, false)
        return DeviceViewHolder(view, onClick)
    }

    override fun onBindViewHolder(holder: DeviceViewHolder, position: Int) {
        holder.bind(getItem(position))
    }

    class DeviceViewHolder(
        itemView: View,
        private val onClick: (DiscoveredDevice) -> Unit
    ) : RecyclerView.ViewHolder(itemView) {
        private val hostLabel: TextView = itemView.findViewById(R.id.tvDeviceHost)
        private val endpointLabel: TextView = itemView.findViewById(R.id.tvDeviceEndpoint)
        private var current: DiscoveredDevice? = null

        init {
            itemView.setOnClickListener {
                current?.let(onClick)
            }
        }

        fun bind(item: DiscoveredDevice) {
            current = item
            hostLabel.text = item.host
            endpointLabel.text = "${item.ip}:${item.port}"
        }
    }
}

private class DeviceDiffCallback : DiffUtil.ItemCallback<DiscoveredDevice>() {
    override fun areItemsTheSame(oldItem: DiscoveredDevice, newItem: DiscoveredDevice): Boolean {
        return oldItem.ip == newItem.ip && oldItem.port == newItem.port
    }

    override fun areContentsTheSame(oldItem: DiscoveredDevice, newItem: DiscoveredDevice): Boolean {
        return oldItem == newItem
    }
}
