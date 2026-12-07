import json

import frappe
from frappe import _
from frappe.model.document import Document

from happy_kitchen.hk_operations import label_template as lt


class LabelTemplate(Document):
	def validate(self):
		try:
			layout = lt.clean(json.loads(self.layout_json or "{}"))
		except (ValueError, TypeError) as e:
			frappe.throw(_(str(e)))
		self.layout_json = json.dumps(layout, ensure_ascii=False)
		self.width_mm, self.height_mm = layout["width_mm"], layout["height_mm"]
