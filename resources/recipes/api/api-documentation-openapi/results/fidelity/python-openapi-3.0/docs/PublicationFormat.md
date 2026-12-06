# PublicationFormat


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | 
**pages** | **int** |  | 
**drm** | **bool** |  | 

## Example

```python
from openapi_client.models.publication_format import PublicationFormat

# TODO update the JSON string below
json = "{}"
# create an instance of PublicationFormat from a JSON string
publication_format_instance = PublicationFormat.from_json(json)
# print the JSON string representation of the object
print(PublicationFormat.to_json())

# convert the object into a dict
publication_format_dict = publication_format_instance.to_dict()
# create an instance of PublicationFormat from a dict
publication_format_from_dict = PublicationFormat.from_dict(publication_format_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


