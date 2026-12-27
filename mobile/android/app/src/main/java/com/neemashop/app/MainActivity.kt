package com.neemashop.app

import android.os.Bundle
import android.view.LayoutInflater
import android.view.ViewGroup
import android.widget.EditText
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import com.neemashop.app.databinding.ActivityMainBinding
import com.neemashop.app.databinding.ItemRowBinding
import kotlinx.coroutines.launch
import java.text.NumberFormat
import java.util.Locale

data class DisplayRow(val title: String, val subtitle: String, val amount: String)

class RowAdapter(private var items: List<DisplayRow>) : RecyclerView.Adapter<RowAdapter.VH>() {
    class VH(val binding: ItemRowBinding) : RecyclerView.ViewHolder(binding.root)

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): VH {
        val binding = ItemRowBinding.inflate(LayoutInflater.from(parent.context), parent, false)
        return VH(binding)
    }

    override fun onBindViewHolder(holder: VH, position: Int) {
        val item = items[position]
        holder.binding.tvTitle.text = item.title
        holder.binding.tvSubtitle.text = item.subtitle
        holder.binding.tvAmount.text = item.amount
    }

    override fun getItemCount(): Int = items.size

    fun submitList(newItems: List<DisplayRow>) {
        items = newItems
        notifyDataSetChanged()
    }
}

class MainActivity : AppCompatActivity() {
    private lateinit var binding: ActivityMainBinding
    private lateinit var adapter: RowAdapter
    private var currentTab = 0

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)

        adapter = RowAdapter(emptyList())
        binding.recyclerView.layoutManager = LinearLayoutManager(this)
        binding.recyclerView.adapter = adapter

        binding.btnServerSettings.setOnClickListener { showServerUrlDialog() }
        binding.swipeRefresh.setOnRefreshListener { loadData() }

        binding.bottomNav.setOnItemSelectedListener { item ->
            currentTab = when (item.itemId) {
                R.id.nav_sales -> 0
                R.id.nav_purchases -> 1
                R.id.nav_products -> 2
                else -> 0
            }
            loadData()
            true
        }

        loadData()
    }

    private fun money(v: Double): String {
        val fmt = NumberFormat.getNumberInstance(Locale.US).apply {
            minimumFractionDigits = 2
            maximumFractionDigits = 2
        }
        return "KSh ${fmt.format(v)}"
    }

    private fun showServerUrlDialog() {
        val input = EditText(this).apply {
            setText(ApiClient.getServerUrl(this@MainActivity))
            hint = "https://yourusername.pythonanywhere.com"
        }
        AlertDialog.Builder(this)
            .setTitle("PythonAnywhere Server URL")
            .setView(input)
            .setPositiveButton("Save") { _, _ ->
                val url = input.text.toString().trim()
                if (url.startsWith("http://") || url.startsWith("https://")) {
                    ApiClient.setServerUrl(this, url)
                    loadData()
                } else {
                    Toast.makeText(this, "Enter a valid http:// or https:// URL", Toast.LENGTH_SHORT).show()
                }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun loadData() {
        binding.swipeRefresh.isRefreshing = true
        val api = ApiClient.create(this)
        lifecycleScope.launch {
            try {
                val summary = api.getSummary()
                binding.tvTotalSales.text = money(summary.total_sales)
                binding.tvTotalPurchases.text = money(summary.total_purchases)
                binding.tvTotalProducts.text = "${summary.total_products} items"

                val rows = when (currentTab) {
                    0 -> api.getSales().map {
                        DisplayRow(it.sales_date, "Cash: ${money(it.cash)} • M-Pesa: ${money(it.mpesa)}", money(it.total))
                    }
                    1 -> api.getPurchases().map {
                        val src = if (it.paid_from_cash == 1) "Daily Sales" else "Collected Money"
                        DisplayRow(it.product_name.ifBlank { "Purchase #${it.id}" }, "${it.purchase_date} • Qty ${it.qty} • $src", money(it.total))
                    }
                    else -> api.getProducts().map {
                        DisplayRow(it.name, "${it.category.ifBlank { "General" }} • Stock: ${it.stock}", money(it.sp))
                    }
                }
                adapter.submitList(rows)
            } catch (e: Exception) {
                Toast.makeText(this@MainActivity, "Sync error: ${e.message}", Toast.LENGTH_LONG).show()
            } finally {
                binding.swipeRefresh.isRefreshing = false
            }
        }
    }
}
