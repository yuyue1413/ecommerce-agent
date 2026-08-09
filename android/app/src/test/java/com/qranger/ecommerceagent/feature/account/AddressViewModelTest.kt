package com.qranger.ecommerceagent.feature.account

import com.qranger.ecommerceagent.domain.model.AddressInput
import com.qranger.ecommerceagent.domain.model.AddressRegion
import com.qranger.ecommerceagent.domain.model.UserAddress
import com.qranger.ecommerceagent.domain.repository.AddressRegionRepository
import com.qranger.ecommerceagent.domain.repository.AddressRepository
import kotlinx.coroutines.Dispatchers
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class AddressViewModelTest {
    @Test
    fun `save creates address and refreshes list`() {
        val repository = FakeAddressRepository()
        val viewModel = AddressViewModel(
            addressRepository = repository,
            addressRegionRepository = FakeAddressRegionRepository(),
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.startCreate()
        viewModel.updateForm {
            it.copy(
                receiverName = "张三",
                phone = "13800000000",
                provinceCode = "310000",
                cityCode = "310100",
                districtCode = "310101",
                streetCode = "310101001000",
                detail = "人民路 1 号",
            )
        }
        viewModel.save()

        assertEquals(1, repository.createdInputs.size)
        assertEquals("张三", viewModel.uiState.value.addresses.first().receiverName)
        assertNull(viewModel.uiState.value.form)
    }

    @Test
    fun `set default updates existing address`() {
        val repository = FakeAddressRepository(
            initial = listOf(
                address("addr-1", isDefault = false),
                address("addr-2", isDefault = true),
            ),
        )
        val viewModel = AddressViewModel(
            addressRepository = repository,
            addressRegionRepository = FakeAddressRegionRepository(),
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.refresh()
        viewModel.setDefault(viewModel.uiState.value.addresses.first())

        assertEquals("addr-1", repository.lastUpdatedId)
        assertEquals(true, repository.lastUpdatedInput?.isDefault)
    }

    @Test
    fun `save requires valid mainland phone`() {
        val repository = FakeAddressRepository()
        val viewModel = AddressViewModel(
            addressRepository = repository,
            addressRegionRepository = FakeAddressRegionRepository(),
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.startCreate()
        viewModel.updateForm {
            it.copy(
                receiverName = "张三",
                phone = "12800000000",
                provinceCode = "310000",
                cityCode = "310100",
                districtCode = "310101",
                streetCode = "310101001000",
                detail = "人民路 1 号",
            )
        }
        viewModel.save()

        assertEquals(0, repository.createdInputs.size)
        assertEquals("请填写正确的大陆手机号", viewModel.uiState.value.errorMessage)
    }

    @Test
    fun `save requires street selection`() {
        val repository = FakeAddressRepository()
        val viewModel = AddressViewModel(
            addressRepository = repository,
            addressRegionRepository = FakeAddressRegionRepository(),
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.startCreate()
        viewModel.updateForm {
            it.copy(
                receiverName = "张三",
                phone = "13800000000",
                provinceCode = "310000",
                cityCode = "310100",
                districtCode = "310101",
                detail = "人民路 1 号",
            )
        }
        viewModel.save()

        assertEquals(0, repository.createdInputs.size)
        assertEquals("请选择街道/乡镇", viewModel.uiState.value.errorMessage)
    }

    @Test
    fun `selecting parent region clears descendants`() {
        val viewModel = AddressViewModel(
            addressRepository = FakeAddressRepository(),
            addressRegionRepository = FakeAddressRegionRepository(),
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.startCreate()
        viewModel.openRegionPicker()
        viewModel.selectRegion(region("110000", null, "province", "北京市"))
        viewModel.selectRegion(region("110100", "110000", "city", "北京市"))
        viewModel.selectRegion(region("110101", "110100", "district", "东城区"))
        viewModel.selectRegion(region("110101001000", "110101", "street", "东华门街道"))
        viewModel.openRegionPicker()
        viewModel.selectRegion(region("310000", null, "province", "上海市"))

        val form = viewModel.uiState.value.form!!
        assertEquals("310000", form.provinceCode)
        assertEquals("", form.cityCode)
        assertEquals("", form.districtCode)
        assertEquals("", form.streetCode)
    }
}

private class FakeAddressRegionRepository : AddressRegionRepository {
    override suspend fun listRegions(parentCode: String?): List<AddressRegion> =
        when (parentCode) {
            null -> listOf(region("110000", null, "province", "北京市"), region("310000", null, "province", "上海市"))
            "110000" -> listOf(region("110100", "110000", "city", "北京市"))
            "110100" -> listOf(region("110101", "110100", "district", "东城区"))
            "110101" -> listOf(region("110101001000", "110101", "street", "东华门街道"))
            "310000" -> listOf(region("310100", "310000", "city", "上海市"))
            "310100" -> listOf(region("310101", "310100", "district", "黄浦区"))
            "310101" -> listOf(region("310101001000", "310101", "street", "南京东路街道"))
            else -> emptyList()
        }
}

private class FakeAddressRepository(
    initial: List<UserAddress> = emptyList(),
) : AddressRepository {
    private var addresses = initial.toMutableList()
    val createdInputs = mutableListOf<AddressInput>()
    var lastUpdatedId: String? = null
    var lastUpdatedInput: AddressInput? = null

    override suspend fun listAddresses(): List<UserAddress> = addresses

    override suspend fun createAddress(input: AddressInput): UserAddress {
        createdInputs += input
        val address = input.toAddress(id = "addr-${createdInputs.size}")
        addresses += address
        return address
    }

    override suspend fun updateAddress(addressId: String, input: AddressInput): UserAddress {
        lastUpdatedId = addressId
        lastUpdatedInput = input
        val updated = input.toAddress(id = addressId)
        addresses = addresses.map { if (it.id == addressId) updated else it.copy(isDefault = false) }.toMutableList()
        return updated
    }

    override suspend fun deleteAddress(addressId: String) {
        addresses.removeAll { it.id == addressId }
    }
}

private fun AddressInput.toAddress(id: String): UserAddress =
    UserAddress(
        id = id,
        receiverName = receiverName,
        phone = phone,
        provinceCode = provinceCode,
        province = "上海市",
        cityCode = cityCode,
        city = "上海市",
        districtCode = districtCode,
        district = "黄浦区",
        streetCode = streetCode,
        street = "南京东路街道",
        detail = detail,
        isDefault = isDefault,
    )

private fun address(id: String, isDefault: Boolean): UserAddress =
    UserAddress(
        id = id,
        receiverName = "张三",
        phone = "13800000000",
        provinceCode = "310000",
        province = "上海",
        cityCode = "310100",
        city = "上海市",
        districtCode = "310101",
        district = "黄浦区",
        streetCode = "310101001000",
        street = "南京东路街道",
        detail = "人民路 1 号",
        isDefault = isDefault,
    )

private fun region(code: String, parentCode: String?, level: String, name: String): AddressRegion =
    AddressRegion(code = code, parentCode = parentCode, level = level, name = name)
