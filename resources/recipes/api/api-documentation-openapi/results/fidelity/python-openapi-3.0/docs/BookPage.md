# BookPage


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**data** | [**List[Book]**](Book.md) |  | 
**page** | **int** |  | 
**limit** | **int** |  | 
**total** | **int** |  | 

## Example

```python
from openapi_client.models.book_page import BookPage

# TODO update the JSON string below
json = "{}"
# create an instance of BookPage from a JSON string
book_page_instance = BookPage.from_json(json)
# print the JSON string representation of the object
print(BookPage.to_json())

# convert the object into a dict
book_page_dict = book_page_instance.to_dict()
# create an instance of BookPage from a dict
book_page_from_dict = BookPage.from_dict(book_page_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


