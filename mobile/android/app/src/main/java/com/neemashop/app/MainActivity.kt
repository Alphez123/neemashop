package com.neemashop.app

import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.os.Bundle
import android.util.Base64
import android.view.LayoutInflater
import android.view.ViewGroup
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.FileProvider
import androidx.core.content.IntentCompat
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import androidx.lifecycle.lifecycleScope
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import com.neemashop.app.databinding.ActivityMainBinding
import com.neemashop.app.databinding.ItemRowBinding
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import retrofit2.HttpException
import java.io.ByteArrayOutputStream
import java.io.File
import java.text.NumberFormat
import java.util.Locale
import java.util.UUID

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
    private var pendingCameraUri: Uri? = null

    private val cameraLauncher = registerForActivityResult(ActivityResultContracts.TakePicture()) { ok ->
        val uri = pendingCameraUri
        if (ok && uri != null) {
            processReceiptUris(listOf(uri))
        }
    }

    private val galleryLauncher = registerForActivityResult(ActivityResultContracts.GetMultipleContents()) { uris: List<Uri> ->
        if (uris.isNotEmpty()) {
            processReceiptUris(uris)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        installSplashScreen()
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)

        adapter = RowAdapter(emptyList())
        binding.recyclerView.layoutManager = LinearLayoutManager(this)
        binding.recyclerView.adapter = adapter

        binding.btnScanReceipt.setOnClickListener { showScanSourceDialog() }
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
        handleIncomingIntent(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleIncomingIntent(intent)
    }

    private fun handleIncomingIntent(intent: Intent?) {
        if (intent == null) return
        val action = intent.action ?: return
        val type = intent.type ?: ""
        if (!type.startsWith("image/")) return

        when (action) {
            Intent.ACTION_SEND -> {
                val uri = IntentCompat.getParcelableExtra(intent, Intent.EXTRA_STREAM, Uri::class.java)
                if (uri != null) {
                    intent.action = ""
                    processReceiptUris(listOf(uri))
                }
            }
            Intent.ACTION_SEND_MULTIPLE -> {
                val uris = IntentCompat.getParcelableArrayListExtra(intent, Intent.EXTRA_STREAM, Uri::class.java)
                if (!uris.isNullOrEmpty()) {
                    intent.action = ""
                    processReceiptUris(uris)
                }
            }
        }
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
            hint = "https://neemashop.pythonanywhere.com"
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

    private fun showScanSourceDialog() {
        val options = arrayOf("Take Photo (Camera)", "Choose Photos from Gallery (1 or more)")
        AlertDialog.Builder(this)
            .setTitle("Scan Supplier Receipt")
            .setItems(options) { _, which ->
                if (which == 0) {
                    val imgFile = File(cacheDir, "receipt_capture_${System.currentTimeMillis()}.jpg")
                    val uri = FileProvider.getUriForFile(this, "${packageName}.fileprovider", imgFile)
                    pendingCameraUri = uri
                    cameraLauncher.launch(uri)
                } else {
                    galleryLauncher.launch("image/*")
                }
            }
            .show()
    }

    private fun downscaleBitmap(bitmap: Bitmap, maxDim: Int = 1600): Bitmap {
        val w = bitmap.width
        val h = bitmap.height
        if (w <= maxDim && h <= maxDim) return bitmap
        val scale = minOf(maxDim.toFloat() / w, maxDim.toFloat() / h)
        return Bitmap.createScaledBitmap(bitmap, (w * scale).toInt(), (h * scale).toInt(), true)
    }

    private fun extractApiError(e: Exception): String {
        if (e is HttpException) {
            val body = e.response()?.errorBody()?.string().orEmpty()
            if (body.isNotBlank()) {
                try {
                    val msg = JSONObject(body).optString("error")
                    if (msg.isNotBlank()) return msg
                } catch (_: Exception) {
                }
            }
            return "HTTP ${e.code()}: ${e.message()}"
        }
        return e.message ?: "Unknown error"
    }

    private fun processReceiptUris(uris: List<Uri>) {
        if (uris.isEmpty()) return
        binding.swipeRefresh.isRefreshing = true
        val api = ApiClient.create(this)
        val totalCount = uris.size
        if (totalCount > 1) {
            Toast.makeText(this, "Extracting $totalCount receipt images with AI...", Toast.LENGTH_SHORT).show()
        } else {
            Toast.makeText(this, "Extracting receipt items with AI...", Toast.LENGTH_SHORT).show()
        }

        lifecycleScope.launch {
            val allItems = mutableListOf<ScannedItem>()
            val suppliers = linkedSetOf<String>()
            var firstDate = ""
            var sumReceiptTotal = 0.0
            var sumCalcTotal = 0.0
            var successCount = 0
            var lastError: String? = null

            try {
                for ((idx, uri) in uris.withIndex()) {
                    try {
                        val b64 = withContext(Dispatchers.IO) {
                            val bitmap = contentResolver.openInputStream(uri)?.use { stream ->
                                BitmapFactory.decodeStream(stream)
                            } ?: return@withContext null
                            val scaled = downscaleBitmap(bitmap)
                            val out = ByteArrayOutputStream()
                            scaled.compress(Bitmap.CompressFormat.JPEG, 85, out)
                            if (scaled !== bitmap) scaled.recycle()
                            bitmap.recycle()
                            Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP)
                        }
                        if (b64 == null) {
                            lastError = "Could not decode image #${idx + 1}"
                            continue
                        }

                        val res = api.scanReceipt(body = ScanReceiptRequest(image_base64 = b64))
                        if (!res.success) {
                            lastError = res.error ?: "Scan failed on image #${idx + 1}"
                            continue
                        }
                        successCount++
                        if (res.supplier.isNotBlank()) suppliers.add(res.supplier.trim())
                        if (firstDate.isBlank() && res.purchase_date.isNotBlank()) firstDate = res.purchase_date
                        sumReceiptTotal += res.receipt_total
                        sumCalcTotal += res.calculated_total
                        allItems.addAll(res.items)
                    } catch (e: Exception) {
                        lastError = extractApiError(e)
                    }
                }

                if (successCount == 0) {
                    Toast.makeText(this@MainActivity, "Scan error: ${lastError ?: "Failed to scan receipt"}", Toast.LENGTH_LONG).show()
                    return@launch
                }
                if (lastError != null && successCount < totalCount) {
                    Toast.makeText(this@MainActivity, "Scanned $successCount/$totalCount images (warning: $lastError)", Toast.LENGTH_LONG).show()
                }

                val combined = ScanReceiptResponse(
                    success = true,
                    supplier = suppliers.joinToString(", "),
                    purchase_date = firstDate,
                    receipt_total = sumReceiptTotal,
                    calculated_total = sumCalcTotal,
                    items = allItems
                )
                showReceiptReviewDialog(combined, successCount)
            } finally {
                binding.swipeRefresh.isRefreshing = false
            }
        }
    }

    private fun showReceiptReviewDialog(res: ScanReceiptResponse, imageCount: Int = 1) {
        val lines = if (res.items.isEmpty()) {
            "(No line items extracted)"
        } else {
            res.items.joinToString("\n") {
                val name = if (it.is_matched) it.matched_product_name else "${it.extracted_name} (NEW)"
                "• $name: ${it.qty} x ${money(it.unit_price)} = ${money(it.total)}"
            }
        }
        val headerNote = if (imageCount > 1) "Scanned $imageCount receipt photos\n" else ""
        val msg = "${headerNote}Supplier: ${res.supplier.ifBlank { "Unknown" }}\n" +
            "Date: ${res.purchase_date.ifBlank { "Today" }}\n" +
            "Receipt Total: ${money(res.receipt_total)}\n" +
            "Calculated Total: ${money(res.calculated_total)}\n\n" +
            lines

        val pad = (16 * resources.displayMetrics.density).toInt()
        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad / 2, pad, 0)
        }
        val tv = TextView(this).apply { text = msg }
        val chkPaidCash = CheckBox(this).apply {
            text = "Paid from Daily Sales Cash"
            setPadding(0, pad / 2, 0, 0)
        }
        container.addView(tv)
        container.addView(chkPaidCash)
        val scroll = ScrollView(this).apply { addView(container) }

        AlertDialog.Builder(this)
            .setTitle("Review Extracted Purchases (${res.items.size} items)")
            .setView(scroll)
            .setPositiveButton("Confirm & Save") { _, _ ->
                saveScannedBatch(res, if (chkPaidCash.isChecked) 1 else 0)
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun saveScannedBatch(res: ScanReceiptResponse, paidFromCash: Int = 0) {
        val api = ApiClient.create(this)
        val batchItems = res.items.map {
            BatchPurchaseItem(
                product_name = if (it.is_matched) it.matched_product_name else it.extracted_name,
                qty = it.qty,
                bp = it.unit_price,
                total = it.total
            )
        }
        lifecycleScope.launch {
            try {
                val resp = api.savePurchaseBatch(
                    body = BatchPurchaseRequest(
                        submission_id = UUID.randomUUID().toString(),
                        date = res.purchase_date,
                        supplier = res.supplier,
                        paid_from_cash = paidFromCash,
                        items = batchItems
                    )
                )
                if (resp.success) {
                    Toast.makeText(this@MainActivity, "Saved ${resp.saved_count} items!", Toast.LENGTH_SHORT).show()
                    loadData()
                } else {
                    Toast.makeText(this@MainActivity, resp.error ?: "Save failed", Toast.LENGTH_LONG).show()
                }
            } catch (e: Exception) {
                Toast.makeText(this@MainActivity, "Save error: ${extractApiError(e)}", Toast.LENGTH_LONG).show()
            }
        }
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
                    0 -> api.getSales().sales.map {
                        DisplayRow(it.sales_date, "Cash: ${money(it.cash)} • M-Pesa: ${money(it.mpesa)}", money(it.total))
                    }
                    1 -> api.getPurchases().purchases.map {
                        val src = if (it.paid_from_cash == 1) "Daily Sales" else "Collected Money"
                        DisplayRow(it.product_name.ifBlank { "Purchase #${it.id}" }, "${it.purchase_date} • Qty ${it.qty} • $src", money(it.total))
                    }
                    else -> api.getProducts().products.map {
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
