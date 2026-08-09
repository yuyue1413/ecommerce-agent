package com.qranger.ecommerceagent.feature.account

import com.qranger.ecommerceagent.domain.model.AddressRegion
import com.qranger.ecommerceagent.domain.model.UserAddress

data class AddressFormState(
    val id: String? = null,
    val receiverName: String = "",
    val phone: String = "",
    val provinceCode: String = "",
    val province: String = "",
    val cityCode: String = "",
    val city: String = "",
    val districtCode: String = "",
    val district: String = "",
    val streetCode: String = "",
    val street: String = "",
    val detail: String = "",
    val isDefault: Boolean = false,
) {
    val isEditing: Boolean
        get() = id != null

    val regionLabel: String
        get() = listOf(province, city, district, street)
            .filter { it.isNotBlank() }
            .joinToString(" ")

    val isPhoneValid: Boolean
        get() = phone.matches(CHINA_MAINLAND_PHONE_REGEX)
}

enum class AddressRegionPickerStep {
    Province,
    City,
    District,
    Street,
}

data class AddressRegionPickerState(
    val provinces: List<AddressRegion> = emptyList(),
    val cities: List<AddressRegion> = emptyList(),
    val districts: List<AddressRegion> = emptyList(),
    val streets: List<AddressRegion> = emptyList(),
    val selectedProvince: AddressRegion? = null,
    val selectedCity: AddressRegion? = null,
    val selectedDistrict: AddressRegion? = null,
    val selectedStreet: AddressRegion? = null,
    val isLoading: Boolean = false,
    val errorMessage: String? = null,
) {
    val currentStep: AddressRegionPickerStep
        get() = when {
            selectedProvince == null -> AddressRegionPickerStep.Province
            selectedCity == null -> AddressRegionPickerStep.City
            selectedDistrict == null -> AddressRegionPickerStep.District
            else -> AddressRegionPickerStep.Street
        }

    val currentOptions: List<AddressRegion>
        get() = when (currentStep) {
            AddressRegionPickerStep.Province -> provinces
            AddressRegionPickerStep.City -> cities
            AddressRegionPickerStep.District -> districts
            AddressRegionPickerStep.Street -> streets
        }
}

data class AddressUiState(
    val addresses: List<UserAddress> = emptyList(),
    val form: AddressFormState? = null,
    val isRegionPickerVisible: Boolean = false,
    val regionPicker: AddressRegionPickerState = AddressRegionPickerState(),
    val isLoading: Boolean = true,
    val isSaving: Boolean = false,
    val deletingId: String? = null,
    val errorMessage: String? = null,
    val feedbackMessage: String? = null,
)

val CHINA_MAINLAND_PHONE_REGEX = Regex("^1[3-9]\\d{9}$")
