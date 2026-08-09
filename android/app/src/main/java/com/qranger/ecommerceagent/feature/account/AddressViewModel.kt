package com.qranger.ecommerceagent.feature.account

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.qranger.ecommerceagent.core.di.AppContainer
import com.qranger.ecommerceagent.data.api.apiErrorMessage
import com.qranger.ecommerceagent.domain.model.AddressInput
import com.qranger.ecommerceagent.domain.model.AddressRegion
import com.qranger.ecommerceagent.domain.model.UserAddress
import com.qranger.ecommerceagent.domain.repository.AddressRegionRepository
import com.qranger.ecommerceagent.domain.repository.AddressRepository
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class AddressViewModel(
    private val addressRepository: AddressRepository = AppContainer.addressRepository,
    private val addressRegionRepository: AddressRegionRepository = AppContainer.addressRegionRepository,
    private val dispatcher: CoroutineDispatcher = Dispatchers.Main.immediate,
) : ViewModel() {
    private val _uiState = MutableStateFlow(AddressUiState())
    val uiState: StateFlow<AddressUiState> = _uiState

    fun refresh() {
        _uiState.update { it.copy(isLoading = true, errorMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching { addressRepository.listAddresses() }
                .onSuccess { addresses ->
                    _uiState.update { it.copy(addresses = addresses, isLoading = false) }
                }
                .onFailure { throwable ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = throwable.apiErrorMessage("收货地址加载失败"),
                        )
                    }
                }
        }
    }

    fun startCreate() {
        _uiState.update {
            it.copy(
                form = AddressFormState(isDefault = it.addresses.isEmpty()),
                feedbackMessage = null,
                errorMessage = null,
            )
        }
    }

    fun startEdit(address: UserAddress) {
        _uiState.update {
            it.copy(
                form = AddressFormState(
                    id = address.id,
                    receiverName = address.receiverName,
                    phone = address.phone,
                    provinceCode = address.provinceCode,
                    province = address.province,
                    cityCode = address.cityCode,
                    city = address.city,
                    districtCode = address.districtCode,
                    district = address.district,
                    streetCode = address.streetCode,
                    street = address.street,
                    detail = address.detail,
                    isDefault = address.isDefault,
                ),
                feedbackMessage = null,
                errorMessage = null,
            )
        }
    }

    fun cancelEdit() {
        _uiState.update { it.copy(form = null, isRegionPickerVisible = false, errorMessage = null) }
    }

    fun updateForm(transform: (AddressFormState) -> AddressFormState) {
        _uiState.update { state ->
            state.copy(form = state.form?.let(transform))
        }
    }

    fun openRegionPicker() {
        val form = _uiState.value.form ?: return
        _uiState.update {
            it.copy(
                isRegionPickerVisible = true,
                regionPicker = form.toPickerState(isLoading = true),
                errorMessage = null,
            )
        }
        viewModelScope.launch(dispatcher) {
            runCatching {
                val selectedProvince = form.regionOrNull(form.provinceCode, null, "province", form.province)
                val selectedCity = form.regionOrNull(form.cityCode, form.provinceCode, "city", form.city)
                val selectedDistrict = form.regionOrNull(form.districtCode, form.cityCode, "district", form.district)
                val selectedStreet = form.regionOrNull(form.streetCode, form.districtCode, "street", form.street)
                AddressRegionPickerState(
                    provinces = addressRegionRepository.listRegions(),
                    cities = selectedProvince?.let { addressRegionRepository.listRegions(it.code) } ?: emptyList(),
                    districts = selectedCity?.let { addressRegionRepository.listRegions(it.code) } ?: emptyList(),
                    streets = selectedDistrict?.let { addressRegionRepository.listRegions(it.code) } ?: emptyList(),
                    selectedProvince = selectedProvince,
                    selectedCity = selectedCity,
                    selectedDistrict = selectedDistrict,
                    selectedStreet = selectedStreet,
                )
            }.onSuccess { picker ->
                _uiState.update { it.copy(regionPicker = picker) }
            }.onFailure { throwable ->
                _uiState.update {
                    it.copy(
                        regionPicker = it.regionPicker.copy(
                            isLoading = false,
                            errorMessage = throwable.apiErrorMessage("地址区域加载失败"),
                        ),
                    )
                }
            }
        }
    }

    fun dismissRegionPicker() {
        _uiState.update { it.copy(isRegionPickerVisible = false) }
    }

    fun selectRegion(region: AddressRegion) {
        when (region.level) {
            "province" -> selectProvince(region)
            "city" -> selectCity(region)
            "district" -> selectDistrict(region)
            "street" -> selectStreet(region)
        }
    }

    fun save() {
        val form = _uiState.value.form ?: return
        val validationMessage = validate(form)
        if (validationMessage != null) {
            _uiState.update { it.copy(errorMessage = validationMessage) }
            return
        }
        _uiState.update { it.copy(isSaving = true, errorMessage = null) }
        viewModelScope.launch(dispatcher) {
            val input = form.toInput()
            runCatching {
                if (form.id == null) {
                    addressRepository.createAddress(input)
                } else {
                    addressRepository.updateAddress(form.id, input)
                }
                addressRepository.listAddresses()
            }.onSuccess { addresses ->
                _uiState.update {
                    it.copy(
                        addresses = addresses,
                        form = null,
                        isSaving = false,
                        feedbackMessage = "地址已保存",
                    )
                }
            }.onFailure { throwable ->
                _uiState.update {
                    it.copy(
                        isSaving = false,
                        errorMessage = throwable.apiErrorMessage("地址保存失败"),
                    )
                }
            }
        }
    }

    fun delete(addressId: String) {
        _uiState.update { it.copy(deletingId = addressId, errorMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching { addressRepository.deleteAddress(addressId) }
                .onSuccess {
                    _uiState.update { state ->
                        state.copy(
                            addresses = state.addresses.filterNot { it.id == addressId },
                            deletingId = null,
                            feedbackMessage = "地址已删除",
                        )
                    }
                }
                .onFailure { throwable ->
                    _uiState.update {
                        it.copy(
                            deletingId = null,
                            errorMessage = throwable.apiErrorMessage("地址删除失败"),
                        )
                    }
                }
        }
    }

    fun setDefault(address: UserAddress) {
        _uiState.update { it.copy(isSaving = true, errorMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching {
                addressRepository.updateAddress(address.id, address.toInput(isDefault = true))
                addressRepository.listAddresses()
            }.onSuccess { addresses ->
                _uiState.update {
                    it.copy(addresses = addresses, isSaving = false, feedbackMessage = "已设为默认地址")
                }
            }.onFailure { throwable ->
                _uiState.update {
                    it.copy(isSaving = false, errorMessage = throwable.apiErrorMessage("默认地址设置失败"))
                }
            }
        }
    }

    private fun validate(form: AddressFormState): String? =
        when {
            form.receiverName.isBlank() -> "请填写收货人"
            form.phone.isBlank() -> "请填写手机号"
            !form.isPhoneValid -> "请填写正确的大陆手机号"
            form.provinceCode.isBlank() -> "请选择省份"
            form.cityCode.isBlank() -> "请选择城市"
            form.districtCode.isBlank() -> "请选择区县"
            form.streetCode.isBlank() -> "请选择街道/乡镇"
            form.detail.isBlank() -> "请填写详细地址"
            else -> null
        }

    private fun selectProvince(region: AddressRegion) {
        _uiState.update { state ->
            state.copy(
                form = state.form?.copy(
                    provinceCode = region.code,
                    province = region.name,
                    cityCode = "",
                    city = "",
                    districtCode = "",
                    district = "",
                    streetCode = "",
                    street = "",
                ),
                regionPicker = state.regionPicker.copy(
                    selectedProvince = region,
                    selectedCity = null,
                    selectedDistrict = null,
                    selectedStreet = null,
                    cities = emptyList(),
                    districts = emptyList(),
                    streets = emptyList(),
                    isLoading = true,
                    errorMessage = null,
                ),
            )
        }
        loadPickerChildren(parentCode = region.code) { picker, children ->
            picker.copy(cities = children, isLoading = false)
        }
    }

    private fun selectCity(region: AddressRegion) {
        _uiState.update { state ->
            state.copy(
                form = state.form?.copy(
                    cityCode = region.code,
                    city = region.name,
                    districtCode = "",
                    district = "",
                    streetCode = "",
                    street = "",
                ),
                regionPicker = state.regionPicker.copy(
                    selectedCity = region,
                    selectedDistrict = null,
                    selectedStreet = null,
                    districts = emptyList(),
                    streets = emptyList(),
                    isLoading = true,
                    errorMessage = null,
                ),
            )
        }
        loadPickerChildren(parentCode = region.code) { picker, children ->
            picker.copy(districts = children, isLoading = false)
        }
    }

    private fun selectDistrict(region: AddressRegion) {
        _uiState.update { state ->
            state.copy(
                form = state.form?.copy(
                    districtCode = region.code,
                    district = region.name,
                    streetCode = "",
                    street = "",
                ),
                regionPicker = state.regionPicker.copy(
                    selectedDistrict = region,
                    selectedStreet = null,
                    streets = emptyList(),
                    isLoading = true,
                    errorMessage = null,
                ),
            )
        }
        loadPickerChildren(parentCode = region.code) { picker, children ->
            picker.copy(streets = children, isLoading = false)
        }
    }

    private fun selectStreet(region: AddressRegion) {
        _uiState.update { state ->
            state.copy(
                form = state.form?.copy(
                    streetCode = region.code,
                    street = region.name,
                ),
                isRegionPickerVisible = false,
                regionPicker = state.regionPicker.copy(selectedStreet = region),
            )
        }
    }

    private fun loadPickerChildren(
        parentCode: String,
        updatePicker: (AddressRegionPickerState, List<AddressRegion>) -> AddressRegionPickerState,
    ) {
        viewModelScope.launch(dispatcher) {
            runCatching { addressRegionRepository.listRegions(parentCode) }
                .onSuccess { children ->
                    _uiState.update { it.copy(regionPicker = updatePicker(it.regionPicker, children)) }
                }
                .onFailure { throwable ->
                    _uiState.update {
                        it.copy(
                            regionPicker = it.regionPicker.copy(
                                isLoading = false,
                                errorMessage = throwable.apiErrorMessage("地址区域加载失败"),
                            ),
                        )
                    }
                }
        }
    }
}

private fun AddressFormState.toInput(): AddressInput =
    AddressInput(
        receiverName = receiverName.trim(),
        phone = phone.trim(),
        provinceCode = provinceCode,
        cityCode = cityCode,
        districtCode = districtCode,
        streetCode = streetCode,
        detail = detail.trim(),
        isDefault = isDefault,
    )

private fun UserAddress.toInput(isDefault: Boolean): AddressInput =
    AddressInput(
        receiverName = receiverName,
        phone = phone,
        provinceCode = provinceCode,
        cityCode = cityCode,
        districtCode = districtCode,
        streetCode = streetCode,
        detail = detail,
        isDefault = isDefault,
    )

private fun AddressFormState.toPickerState(isLoading: Boolean): AddressRegionPickerState =
    AddressRegionPickerState(
        selectedProvince = regionOrNull(provinceCode, null, "province", province),
        selectedCity = regionOrNull(cityCode, provinceCode, "city", city),
        selectedDistrict = regionOrNull(districtCode, cityCode, "district", district),
        selectedStreet = regionOrNull(streetCode, districtCode, "street", street),
        isLoading = isLoading,
    )

private fun AddressFormState.regionOrNull(code: String, parentCode: String?, level: String, name: String): AddressRegion? =
    code.takeIf { it.isNotBlank() }?.let {
        AddressRegion(
            code = it,
            parentCode = parentCode?.takeIf(String::isNotBlank),
            level = level,
            name = name,
        )
    }
