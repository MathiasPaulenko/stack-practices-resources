# BooksApi

All URIs are relative to *https://api.example.com/v1*

| Method | HTTP request | Description |
|------------- | ------------- | -------------|
| [**createBook**](BooksApi.md#createBook) | **POST** /books | Create a book |
| [**getBook**](BooksApi.md#getBook) | **GET** /books/{id} | Get a deprecated book lookup |
| [**listBooks**](BooksApi.md#listBooks) | **GET** /books | List books |


<a id="createBook"></a>
# **createBook**
> Book createBook(bookInput)

Create a book

Creates a catalog book.

### Example
```java
// Import classes:
import org.openapitools.client.ApiClient;
import org.openapitools.client.ApiException;
import org.openapitools.client.Configuration;
import org.openapitools.client.auth.*;
import org.openapitools.client.models.*;
import org.openapitools.client.api.BooksApi;

public class Example {
  public static void main(String[] args) {
    ApiClient defaultClient = Configuration.getDefaultApiClient();
    defaultClient.setBasePath("https://api.example.com/v1");
    
    // Configure HTTP bearer authorization: BearerAuth
    HttpBearerAuth BearerAuth = (HttpBearerAuth) defaultClient.getAuthentication("BearerAuth");
    BearerAuth.setBearerToken("BEARER TOKEN");

    BooksApi apiInstance = new BooksApi(defaultClient);
    BookInput bookInput = new BookInput(); // BookInput | 
    try {
      Book result = apiInstance.createBook(bookInput);
      System.out.println(result);
    } catch (ApiException e) {
      System.err.println("Exception when calling BooksApi#createBook");
      System.err.println("Status code: " + e.getCode());
      System.err.println("Reason: " + e.getResponseBody());
      System.err.println("Response headers: " + e.getResponseHeaders());
      e.printStackTrace();
    }
  }
}
```

### Parameters

| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **bookInput** | [**BookInput**](BookInput.md)|  | |

### Return type

[**Book**](Book.md)

### Authorization

[BearerAuth](../README.md#BearerAuth)

### HTTP request headers

 - **Content-Type**: application/json
 - **Accept**: application/json, application/problem+json

### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **201** | Book created |  -  |
| **409** | Conflicting resource |  -  |

<a id="getBook"></a>
# **getBook**
> Book getBook(id)

Get a deprecated book lookup

Use &#x60;/v2/publications/{id}&#x60; after the sunset date. The API sends Deprecation and Sunset headers.

### Example
```java
// Import classes:
import org.openapitools.client.ApiClient;
import org.openapitools.client.ApiException;
import org.openapitools.client.Configuration;
import org.openapitools.client.models.*;
import org.openapitools.client.api.BooksApi;

public class Example {
  public static void main(String[] args) {
    ApiClient defaultClient = Configuration.getDefaultApiClient();
    defaultClient.setBasePath("https://api.example.com/v1");

    BooksApi apiInstance = new BooksApi(defaultClient);
    String id = "id_example"; // String | 
    try {
      Book result = apiInstance.getBook(id);
      System.out.println(result);
    } catch (ApiException e) {
      System.err.println("Exception when calling BooksApi#getBook");
      System.err.println("Status code: " + e.getCode());
      System.err.println("Reason: " + e.getResponseBody());
      System.err.println("Response headers: " + e.getResponseHeaders());
      e.printStackTrace();
    }
  }
}
```

### Parameters

| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **id** | **String**|  | |

### Return type

[**Book**](Book.md)

### Authorization

No authorization required

### HTTP request headers

 - **Content-Type**: Not defined
 - **Accept**: application/json, application/problem+json

### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Book found |  -  |
| **404** | Resource not found |  -  |

<a id="listBooks"></a>
# **listBooks**
> BookPage listBooks(page, limit)

List books

Returns one page of catalog books.

### Example
```java
// Import classes:
import org.openapitools.client.ApiClient;
import org.openapitools.client.ApiException;
import org.openapitools.client.Configuration;
import org.openapitools.client.models.*;
import org.openapitools.client.api.BooksApi;

public class Example {
  public static void main(String[] args) {
    ApiClient defaultClient = Configuration.getDefaultApiClient();
    defaultClient.setBasePath("https://api.example.com/v1");

    BooksApi apiInstance = new BooksApi(defaultClient);
    Integer page = 1; // Integer | 
    Integer limit = 20; // Integer | 
    try {
      BookPage result = apiInstance.listBooks(page, limit);
      System.out.println(result);
    } catch (ApiException e) {
      System.err.println("Exception when calling BooksApi#listBooks");
      System.err.println("Status code: " + e.getCode());
      System.err.println("Reason: " + e.getResponseBody());
      System.err.println("Response headers: " + e.getResponseHeaders());
      e.printStackTrace();
    }
  }
}
```

### Parameters

| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **page** | **Integer**|  | [optional] [default to 1] |
| **limit** | **Integer**|  | [optional] [default to 20] |

### Return type

[**BookPage**](BookPage.md)

### Authorization

No authorization required

### HTTP request headers

 - **Content-Type**: Not defined
 - **Accept**: application/json, application/problem+json

### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | A page of books |  -  |
| **401** | Authentication failed |  -  |

