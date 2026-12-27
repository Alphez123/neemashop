package com.neemashop.app

import android.content.Context
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.GET
import retrofit2.http.Query

data class SummaryResponse(
    val total_sales: Double = 0.0,
    val total_purchases: Double = 0.0,
    val total_products: Int = 0,
    val stock_value: Double = 0.0
)

data class SaleItem(
    val sales_date: String = "",
    val cash: Double = 0.0,
    val mpesa: Double = 0.0,
    val stock_spent: Double = 0.0,
    val total: Double = 0.0
)

data class PurchaseItem(
    val id: Int = 0,
    val purchase_date: String = "",
    val product_name: String = "",
    val qty: Double = 0.0,
    val bp: Double = 0.0,
    val total: Double = 0.0,
    val paid_from_cash: Int = 0
)

data class ProductItem(
    val id: Int = 0,
    val name: String = "",
    val category: String = "",
    val bp: Double = 0.0,
    val sp: Double = 0.0,
    val stock: Double = 0.0
)

interface NeemaApiService {
    @GET("api/summary")
    suspend fun getSummary(): SummaryResponse

    @GET("api/sales")
    suspend fun getSales(@Query("limit") limit: Int = 50): List<SaleItem>

    @GET("api/purchases")
    suspend fun getPurchases(@Query("limit") limit: Int = 50): List<PurchaseItem>

    @GET("api/products")
    suspend fun getProducts(): List<ProductItem>
}

object ApiClient {
    private const val PREFS_NAME = "neema_prefs"
    private const val KEY_SERVER_URL = "server_url"
    private const val DEFAULT_URL = "https://yourusername.pythonanywhere.com/"

    fun getServerUrl(context: Context): String {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val raw = prefs.getString(KEY_SERVER_URL, DEFAULT_URL) ?: DEFAULT_URL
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
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(NeemaApiService::class.java)
    }
}
