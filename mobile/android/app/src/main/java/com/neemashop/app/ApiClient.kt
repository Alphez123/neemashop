package com.neemashop.app

import android.content.Context
import com.google.gson.annotations.SerializedName
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.POST
import retrofit2.http.Query
import java.util.concurrent.TimeUnit

data class SummaryResponse(
    val total_sales: Double = 0.0,
    @SerializedName("total_stock_bought_cash")
    val total_purchases: Double = 0.0,
    val total_products: Int = 0,
    val stock_value: Double = 0.0
)

data class SaleItem(
    @SerializedName("date")
    val sales_date: String = "",
    val cash: Double = 0.0,
    val mpesa: Double = 0.0,
    val stock_spent: Double = 0.0,
    val total: Double = 0.0
)

data class SalesResponse(
    val success: Boolean = false,
    val sales: List<SaleItem> = emptyList()
)

data class PurchaseItem(
    val id: Int = 0,
    @SerializedName("date")
    val purchase_date: String = "",
    @SerializedName("item")
    val product_name: String = "",
    val qty: Double = 0.0,
    val bp: Double = 0.0,
    val total: Double = 0.0,
    val paid_from_cash: Int = 0
)

data class PurchasesResponse(
    val success: Boolean = false,
    val purchases: List<PurchaseItem> = emptyList()
)

data class ProductItem(
    val id: Int = 0,
    val name: String = "",
    val category: String = "",
    val bp: Double = 0.0,
    val sp: Double = 0.0,
    val stock: Double = 0.0
)

data class ProductsResponse(
    val success: Boolean = false,
    val products: List<ProductItem> = emptyList()
)

data class ScannedItem(
    val extracted_name: String = "",
    val matched_product_name: String = "",
    val is_matched: Boolean = false,
    var qty: Double = 0.0,
    var unit_price: Double = 0.0,
    var total: Double = 0.0
)

data class ScanReceiptRequest(
    val image_base64: String,
    val filename: String = "receipt.jpg",
    val auth_token: String = "pwa_session_auth_ok"
)

data class ScanReceiptResponse(
    val success: Boolean = false,
    val error: String? = null,
    val supplier: String = "",
    val purchase_date: String = "",
    val receipt_total: Double = 0.0,
    val calculated_total: Double = 0.0,
    val items: List<ScannedItem> = emptyList()
)

data class BatchPurchaseItem(
    val product_name: String,
    val qty: Double,
    val bp: Double,
    val total: Double,
    val notes: String = "Scanned Receipt"
)

data class BatchPurchaseRequest(
    val submission_id: String,
    val date: String,
    val supplier: String,
    val paid_from_cash: Int = 0,
    val auth_token: String = "pwa_session_auth_ok",
    val items: List<BatchPurchaseItem>
)

data class BatchPurchaseResponse(
    val success: Boolean = false,
    val saved_count: Int = 0,
    val error: String? = null
)

interface NeemaApiService {
    @GET("api/summary")
    suspend fun getSummary(): SummaryResponse

    @GET("api/sales")
    suspend fun getSales(@Query("limit") limit: Int = 50): SalesResponse

    @GET("api/purchases")
    suspend fun getPurchases(@Query("limit") limit: Int = 50): PurchasesResponse

    @GET("api/products")
    suspend fun getProducts(): ProductsResponse

    @POST("api/receipts/scan")
    suspend fun scanReceipt(
        @Header("Authorization") auth: String = "Bearer pwa_session_auth_ok",
        @Body body: ScanReceiptRequest
    ): ScanReceiptResponse

    @POST("api/purchases/batch")
    suspend fun savePurchaseBatch(
        @Header("Authorization") auth: String = "Bearer pwa_session_auth_ok",
        @Body body: BatchPurchaseRequest
    ): BatchPurchaseResponse
}

object ApiClient {
    private const val PREFS_NAME = "neema_prefs"
    private const val KEY_SERVER_URL = "server_url"
    private const val DEFAULT_URL = "https://neemashop.pythonanywhere.com/"

    private val httpClient: OkHttpClient by lazy {
        OkHttpClient.Builder()
            .connectTimeout(30, TimeUnit.SECONDS)
            .readTimeout(60, TimeUnit.SECONDS)
            .writeTimeout(60, TimeUnit.SECONDS)
            .build()
    }

    fun getServerUrl(context: Context): String {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val raw = prefs.getString(KEY_SERVER_URL, DEFAULT_URL) ?: DEFAULT_URL
        if (raw.contains("yourusername.pythonanywhere.com")) {
            return DEFAULT_URL
        }
        return if (raw.endsWith("/")) raw else "$raw/"
    }

    fun setServerUrl(context: Context, url: String) {
        val clean = url.trim().let { if (it.endsWith("/")) it else "$it/" }
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putString(KEY_SERVER_URL, clean)
            .apply()
    }

    fun create(context: Context): NeemaApiService {
        return Retrofit.Builder()
            .baseUrl(getServerUrl(context))
            .client(httpClient)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(NeemaApiService::class.java)
    }
}
