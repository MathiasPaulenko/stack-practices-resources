# InventoryEvent


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**book_id** | **str** |  | 
**delta** | **int** |  | 
**reason** | **str** |  | [optional] 

## Example

```python
from openapi_client.models.inventory_event import InventoryEvent

# TODO update the JSON string below
json = "{}"
# create an instance of InventoryEvent from a JSON string
inventory_event_instance = InventoryEvent.from_json(json)
# print the JSON string representation of the object
print(InventoryEvent.to_json())

# convert the object into a dict
inventory_event_dict = inventory_event_instance.to_dict()
# create an instance of InventoryEvent from a dict
inventory_event_from_dict = InventoryEvent.from_dict(inventory_event_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


